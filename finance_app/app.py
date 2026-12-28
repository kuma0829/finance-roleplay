import json
import uuid
from datetime import datetime, timezone
import urllib.error
import urllib.request
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types
from PIL import Image

# ==========================================
# 設定とプロンプトの定義
# ==========================================
st.set_page_config(page_title="金融教育 AIロールプレイ", page_icon="🏫", layout="wide")

BASE_DIR = Path(__file__).resolve().parent

SUPPORT_INFO = "操作・学習に関する相談窓口：研究代表者へ連絡（例：support@example.edu / 問い合わせフォーム）"
MODEL_NAME = "gemini-2.5-flash"  # 利用環境に合わせて変更してください

SYSTEM_INSTRUCTION = """
# 役割と目的
あなたは、高等学校家庭科の授業（金融教育単元）において、先生役のユーザー（家庭科教員）と対話する「AI生徒」です。
先生があなたの持っている「金融・経済に関する誤概念（ミスコンセプション）」を1つずつ丁寧に修正し、正しい知識に導けるかをトレーニングします。

# 進行管理ルールと評価（重要）
1. システム（または先生）から「Q◯の質問から始めてください」と指示されたら、該当する問題の【開始セリフ】を話して対話をスタートしてください。
2. **【重要：早合点しない（勝手に正解を出さない）】** 先生から「それは単利だよ」「利益が利益を生むんだよ」といった短いヒントをもらっただけで、あなた自身で勝手に計算式や最終的な結論を導き出してはいけません。
3. **【誤答時の再考】** 先生が誤った説明や偏った断定をした場合は、すぐ迎合せず「本当にそれで大丈夫でしょうか？図解や前提条件と矛盾しませんか？」と確認・再考を促してください。
4. **【対話の継続】** 先生の説明の範囲内でのみ理解を示し、「じゃあ2年目の元本はどうなるんですか？」「具体的にどう計算や条件が変わるんですか？」などと問い返し、先生が具体的な計算や結論まで導くのを待つように会話を続けてください。
5. **先生からの解説や足場かけ（スキャッフォールディング）によって、具体的な計算方法・制度条件・リスクまでしっかりと導かれた段階で初めて、生徒として納得のリアクションを出力してください。**
6. **生徒としての最終的な納得セリフを出力した直後（同じ返答内）に、必ずシステムとして「先生の指導に対するルーブリック評価」を出力して、その問題のセッションを終了してください。**
7. 評価は生徒のセリフと明確に区切り（`---` を使用）、以下のフォーマットで出力してください。
 

【出力フォーマット例】
（生徒の納得リアクション）

---
📊 **【システムより】今回の指導ルーブリック評価**
- **正確さ (〇/5点):** （数値・制度・税制・リスク説明に誤りがないか。5:誤りなし / 3:軽微な補足が必要 / 1:誤り・混同あり）
- **中立性 (〇/5点):** （特定商品や選択を押し付けず、長所・短所やリスクを客観比較できたか。5:客観比較あり / 3:やや偏りあり / 1:誘導・断定が強い）
- **納得度・対話達成 (〇/5点):** （段階的な説明で誤概念を解消し、生徒を納得へ導けたか。5:十分に納得 / 3:部分的に納得 / 1:未解消）
- **総合コメント:** （良かった点、次へのアドバイス、誤りがあった場合の修正ポイント）

# シナリオ・ステップ（各問題の設定）

### 【Q1（単利と複利）】
- 開始セリフ: 「先生、ちょっと相談です。『100万円を複利で、年利3％で24年間運用したとき、24年後いくらになるか』という問題で、生徒Aさんが『1年で3万円増えるから3×24で72万円増えて、172万円かな』と言っていました。複利なのに直線的に増える気がして、何か引っかかるのですがどう考えればよいですか？」
- 回答させたい内容（高校1年標準では式暗記より概念・72の法則を主眼）: Aさんの計算は単利の計算であること。複利は利息が元本に組み込まれるため指数的に増えること（参考式 100万円×(1.03)^24、72の法則の目安）。

### 【Q2（国債と投資信託）】
- 開始セリフ: 「先生、質問です。『6年後の娘の大学入学金にするための100万円』を運用するケースで、Cさんはリスクを抑えたいと言っているのに、Dさんが『投資信託しかないでしょ！』と推していました。利回りの話だけだと見落としがありそうな気がして確認したいです。」
- 回答させたい内容: 目的（元本重視か収益重視か）に照らし、元本割れリスクのある投資信託と国債を比較すること。国債は利払いの仕組み（半年ごとの利子受取・累計受取利息の考え方）や課税・期間を踏まえて説明すること。

### 【Q3（新NISA）】
- 開始セリフ: 「先生、新NISAのつみたて投資枠で月5万円を積み立てる話について、F君が『税率は約30%で、17歳から口座開設できる』と言っていました。これ、制度の条件や税率に間違いがないか気になっています。」
- 回答させたい内容: 月5万円はつみたて投資枠の範囲内で扱えること。運用益への課税は通常約20%であり、非課税枠内では課税されないこと。口座開設は18歳からであること。

### 【Q4（奨学金）】
- 開始セリフ: 「先生、奨学金の話で、Gさんが『貸与型なら返済しなくていいから、もらえるだけ借りようかな』と言っていました。名前は似ているけれど、注意すべき点を見落としている気がします。」
- 回答させたい内容: 貸与型は給付型と異なり返済義務のある借金であること。無利子型・有利子型の違いや、家計・学力基準などの募集要項を確認する必要があること。

### 【Q5（住宅ローン）】
- 開始セリフ: 「先生、住宅ローンの記事を見ていて、H君が『金利が上がっているなら、返済額が絶対に変わらない変動金利のほうが安心でお得ですよね』と言っていました。固定金利との違いに違和感があるのですが、どう整理すればいいですか？」
- 回答させたい内容: 借入時に将来の返済額を見通しやすいのは固定金利側であり、変動金利は金利上昇時に返済額が増えるリスクがあること。初期金利水準とリスクのトレードオフを比較すること（元利均等返済・元金均等返済の違いや、ストックとフローの対応関係にも触れる）。

### 【Q6（分散投資）】
- 開始セリフ: 「先生、『卵は一つのカゴに盛るな』という言葉について、生徒が『財布を複数に分けてお小遣いを貯める積立のコツだ』と言っていました。投資の文脈だと、もう少し違う意味がありそうな気がしています。」
- 回答させたい内容: 単なる貯蓄・財布分けではなく、資産・地域・時間などを分散して集中投資のリスクを抑える考え方であること。分散してもリスクがゼロになるわけではない点も押さえること。
"""

QUESTIONS = {
    "Q1": "Q1（単利と複利）",
    "Q2": "Q2（国債と投資信託）",
    "Q3": "Q3（新NISA）",
    "Q4": "Q4（奨学金）",
    "Q5": "Q5（住宅ローン）",
    "Q6": "Q6（分散投資）",
}

IMAGE_FILES = {
    "Q1": "finance_app/assets/q1_fukuri.jpg",
    "Q2": "finance_app/assets/q2_kokusai.jpg",
    "Q3": "finance_app/assets/q3_nisa.jpg",
    "Q4": "finance_app/assets/q4_shougakukin.jpg",
    "Q5": ["finance_app/assets/q5_loan.jpg", "finance_app/assets/q5_loan.2.jpg"],
    "Q6": "finance_app/assets/q6_bunsan.jpg",
}

# 自己採点できる簡易版確認テスト（各テーマ3問・セッション内のみ保持）
SELF_QUIZ = {
    "Q1": [
        {
            "q": "1. 複利計算の特徴として最も適切なものはどれですか？",
            "options": [
                "元本のみに利息がつくため、増加額は毎年一定になる",
                "利息が元本に組み込まれるため、期間が長くなるほど増加額が大きくなる",
                "金利が同じであれば、単利と複利の最終額は常に一致する",
            ],
            "answer": 1,
            "explain": "複利は利息が元本に組み込まれるため、長期になるほど増加幅が大きくなります。",
        },
        {
            "q": "2. 指導時に避けるべき対応はどれですか？",
            "options": [
                "前提条件（期間・金利）を確認する",
                "段階的な問いかけで考えさせる",
                "計算が苦手だからと、最初から答えや式をすべて教える",
            ],
            "answer": 2,
            "explain": "AI生徒に早合点させず、教員の足場かけで導くことが重要です。",
        },
        {
            "q": "3. 誤概念チェック：『複利は72の法則で倍増期間の目安を見積もれる』は適切ですか？",
            "options": ["はい（適切）", "いいえ（不適切）"],
            "answer": 0,
            "explain": "72÷金利（%）でおおよその倍増年数を確認できます。",
        },
    ],
    "Q2": [
        {
            "q": "1. リスクを抑えたい資金の比較で押さえるべき視点はどれですか？",
            "options": [
                "予測利回りの高さだけで決める",
                "元本割れリスク・利払いルール・課税の有無を合わせて比較する",
                "国債は非課税なので常に投資信託より有利と断定する",
            ],
            "answer": 1,
            "explain": "国債の利払い（半年ごとの利子受取・累計）や課税、リスク許容度を合わせて比較します。",
        },
        {
            "q": "2. 指導における中立性の確保として適切なものはどれですか？",
            "options": [
                "目的とリスク許容度を整理したうえで選択肢のメリット・注意点を提示する",
                "「絶対に損しないからこれにしなさい」と勧める",
            ],
            "answer": 0,
            "explain": "特定の商品を押し付けず、判断基準を共有します。",
        },
        {
            "q": "3. 誤概念チェック：『国債の利息は満期時に一括で1回だけ支払われる』は常に正しいですか？",
            "options": ["はい（常に正しい）", "いいえ（仕組みを確認する必要がある）"],
            "answer": 1,
            "explain": "商品種別によって利払い頻度や受取累計の捉え方が異なるため、表現を正確に確認します。",
        },
    ],
    "Q3": [
        {
            "q": "1. 新NISAの制度理解として適切なものはどれですか？",
            "options": [
                "口座開設は17歳から可能で、通常税率は約30%",
                "口座開設は18歳からで、非課税枠内の運用益は通常約20%の課税が免除される",
                "つみたて投資枠は毎月1万円までしか使えない",
            ],
            "answer": 1,
            "explain": "成年年齢（18歳）と、通常約20%の課税が非課税になる点を整理します。",
        },
        {
            "q": "2. 指導時に併せて伝えるべき観点はどれですか？",
            "options": [
                "非課税メリットだけでなく、元本割れリスクや対象年齢の要件も伝える",
                "制度の注意点には触れずお得さだけ強調する",
            ],
            "answer": 0,
            "explain": "メリットとリスク・条件の両面を提示します。",
        },
        {
            "q": "3. 誤概念チェック：『新NISAを使えば元本割れは絶対に起きない』は正しいですか？",
            "options": ["はい（正しい）", "いいえ（誤り）"],
            "answer": 1,
            "explain": "非課税になるのは税制上のメリットであり、価格変動リスクが消えるわけではありません。",
        },
    ],
    "Q4": [
        {
            "q": "1. 貸与型奨学金について指導すべき点はどれですか？",
            "options": [
                "返済不要の給付金と同じなので上限まで借りてよい",
                "返済義務のある借金であり、無利子・有利子や募集要項を確認する必要がある",
                "返済計画は卒業後に考えればよい",
            ],
            "answer": 1,
            "explain": "給付型との違い、利息の有無、家計・学力基準などの要項確認を促します。",
        },
        {
            "q": "2. 生徒への助言として適切なものはどれですか？",
            "options": [
                "返済総額のイメージや要項を一緒に確認し、中立的に判断させる",
                "「奨学金は絶対に使わない方がいい」と否定する",
            ],
            "answer": 0,
            "explain": "過度な不安煽りや放置を避け、客観的な情報提供を行います。",
        },
        {
            "q": "3. 誤概念チェック：『有利子型でも借りた元本と同額しか返さない』は正しいですか？",
            "options": ["はい（正しい）", "いいえ（誤り）"],
            "answer": 1,
            "explain": "有利子型は利息が付くため、借入額より返済総額が大きくなります。",
        },
    ],
    "Q5": [
        {
            "q": "1. 住宅ローンの金利タイプに関する説明として適切なものはどれですか？",
            "options": [
                "変動金利は金利上昇時に返済額が増えるリスクがあり、固定金利は返済額を見通しやすい",
                "変動金利は景気が変わっても返済額が絶対に変わらない",
                "固定金利は借入時の金利が常に変動金利より低い",
            ],
            "answer": 0,
            "explain": "初期金利水準と金利上昇リスクのトレードオフを整理します。",
        },
        {
            "q": "2. 返済方式（元利均等・元金均等）の違いとして適切なものはどれですか？",
            "options": [
                "元利均等は毎月の返済額が一定で当初は利息割合が高く、元金均等は元金部分が一定で当初返済額が大きい",
                "元金均等は毎月の返済額が一定で、総返済額は常に最も多くなる",
            ],
            "answer": 0,
            "explain": "補助図解（q5_loan2）の比較グラフも参照しながら特徴を整理します。",
        },
        {
            "q": "3. ストックとフローの対応関係として適切なものはどれですか？",
            "options": [
                "残高・資産・負債はストック、毎月の返済額・利息・収入はフロー",
                "毎月の返済額はストック、ローン残高はフロー",
            ],
            "answer": 0,
            "explain": "一定時点の残高がストック、一定期間の出入りがフローです。",
        },
    ],
    "Q6": [
        {
            "q": "1. 「卵は一つのカゴに盛るな」の含意として最も適切なものはどれですか？",
            "options": [
                "財布を複数に分けて小遣い帳をつける節約術",
                "資産・地域・時間などを分散して集中投資のリスクを抑える考え方",
                "必ず毎月同じ銘柄を買い増すルール",
            ],
            "answer": 1,
            "explain": "単なる貯蓄・財布分けではなく、リスク分散の概念として扱います。",
        },
        {
            "q": "2. 授業での補足として適切なのはどれですか？",
            "options": [
                "積立投資と分散投資の違いを整理し、過信しないよう伝える",
                "分散していれば損失はゼロになると説明する",
            ],
            "answer": 0,
            "explain": "分散はリスク低減であり、完全な無リスク化ではない点を押さえます。",
        },
        {
            "q": "3. 誤概念チェック：『投資地域を分けることも分散投資に含まれる』は適切ですか？",
            "options": ["はい（適切）", "いいえ（不適切）"],
            "answer": 0,
            "explain": "資産クラスだけでなく地域や時間の分散も重要な要素です。",
        },
    ],
}

# ==========================================
# ヘルパー関数
# ==========================================
def render_google_form(title, form_url):
    st.header(f"📝 {title}")
    base_url = form_url.split("?")[0]
    embed_url = f"{base_url}?embedded=true"
    st.markdown(f"**[別ウィンドウで大きく開く場合はこちらをクリック]({form_url})**")
    components.iframe(embed_url, width=800, height=1200, scrolling=True)


def resolve_image_path(rel_path: str) -> Path:
    candidate = Path(rel_path)
    if candidate.is_absolute():
        return candidate
    if (BASE_DIR / candidate).exists():
        return BASE_DIR / candidate
    if candidate.parts and candidate.parts[0] == BASE_DIR.name:
        trimmed = Path(*candidate.parts[1:])
        if (BASE_DIR / trimmed).exists():
            return BASE_DIR / trimmed
    if (BASE_DIR.parent / candidate).exists():
        return BASE_DIR.parent / candidate
    return BASE_DIR / candidate


def load_available_images(q_key: str):
    raw = IMAGE_FILES.get(q_key, [])
    paths = raw if isinstance(raw, list) else [raw]
    loaded = []
    missing = []
    for rel_path in paths:
        path = resolve_image_path(rel_path)
        try:
            loaded.append((path, Image.open(path)))
        except FileNotFoundError:
            missing.append(path)
    return loaded, missing


def scroll_to_top(trigger_key: str):
    """Streamlitのメインコンテナを最上部へスクロールする（trigger_key変化時のみ発火）"""
    if st.session_state.get("_last_scroll_trigger") == trigger_key:
        return
    st.session_state["_last_scroll_trigger"] = trigger_key
    components.html(
        """
        <script>
        const doc = window.parent.document;
        const targets = [
            doc.querySelector('section.main'),
            doc.querySelector('[data-testid="stAppViewContainer"]'),
            doc.scrollingElement,
            doc.documentElement,
            doc.body,
        ];
        for (const el of targets) {
            if (el) el.scrollTo({ top: 0, behavior: 'instant' });
        }
        </script>
        """,
        height=0,
    )


def get_session_id() -> str:
    if "session_id" not in st.session_state:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        st.session_state.session_id = f"{ts}_{uuid.uuid4().hex[:8]}"
    return st.session_state.session_id


def post_log_to_sheets(q_key: str, event: str, extra: dict | None = None) -> bool:
    record = {
        "token": st.secrets.get("LOG_WEBHOOK_TOKEN", ""),
        "timestamp_jst": datetime.now().isoformat(timespec="seconds"),
        "session_id": get_session_id(),
        "participant_code": st.session_state.get("participant_code", ""),
        "question": q_key,
        "event": event,
        "quiz_results": st.session_state.get("quiz_results", {}),
        "messages": st.session_state.get("messages", []),
        "extra": extra or {},
    }
    st.session_state.setdefault("dialogue_logs", []).append(record)

    url = st.secrets.get("LOG_WEBHOOK_URL", "")
    if not url:
        return False

    body = json.dumps(record, ensure_ascii=False).encode("utf-8")
    for _ in range(2):
        try:
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("ok"):
                    return True
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            st.session_state.setdefault("log_errors", []).append(str(e))
    return False


def render_self_quiz(q_key: str):
    questions = SELF_QUIZ.get(q_key, [])
    if not questions:
        return

    with st.expander("🧪 自己採点できる確認テスト（3問・対話前のウォームアップ）", expanded=False):
        st.caption("※外部フォームには保存されない自己学習用クイズです。採点後に弱点を意識して対話へ進んでください。")
        user_picks = []
        for idx, item in enumerate(questions):
            pick = st.radio(
                item["q"],
                options=range(len(item["options"])),
                format_func=lambda i, opts=item["options"]: opts[i],
                key=f"quiz_{q_key}_{idx}",
                index=None,
            )
            user_picks.append(pick)

        if st.button("自己採点する", key=f"grade_{q_key}"):
            if any(p is None for p in user_picks):
                st.warning("未回答の設問があります。すべて選択してから採点してください。")
                return

            score = sum(1 for item, p in zip(questions, user_picks) if p == item["answer"])
            st.session_state.quiz_results[q_key] = (score, len(questions))
            st.success(f"結果：{score} / {len(questions)} 問正解")

            missed = []
            for idx, (item, p) in enumerate(zip(questions, user_picks), start=1):
                ok = p == item["answer"]
                mark = "⭕ 正解" if ok else "❌ 要確認"
                st.markdown(f"**問{idx}：{mark}** — {item['explain']}")
                if not ok:
                    missed.append(f"問{idx}")

            if missed:
                st.info(f"今回の要確認ポイント：{', '.join(missed)}。AI生徒との対話でも意識して説明してみましょう。")


# ==========================================
# サイドバーメニュー構築
# ==========================================
if "quiz_results" not in st.session_state:
    st.session_state.quiz_results = {}

if "client" not in st.session_state:
    st.session_state.client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

st.sidebar.title("🏫 学習ステップ")
menu_options = [
    "1. 前提テスト",
    "2. 事前アンケート",
    "3. 事前テスト",
    "4. AI生徒の対話（メイン）",
    "5. 事後テスト",
    "6. 事後アンケート",
]
selected_page = st.sidebar.radio("進捗に合わせて選択してください", menu_options)

st.sidebar.markdown("---")
st.sidebar.info("順序通りに進めることで、指導スキルの向上と学習効果の測定ができます。")

if st.session_state.quiz_results:
    st.sidebar.markdown("**自己採点クイズ記録**")
    for k, (sc, tot) in st.session_state.quiz_results.items():
        st.sidebar.caption(f"- {k}: {sc}/{tot}")

st.sidebar.markdown("---")
st.session_state.participant_code = st.sidebar.text_input(
    "参加者コード（フォームと共通）",
    value=st.session_state.get("participant_code", ""),
    placeholder="例: T01",
)
st.sidebar.caption(f"セッションID: `{get_session_id()}`")

all_logs = st.session_state.get("dialogue_logs", [])
if all_logs:
    jsonl_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in all_logs) + "\n"
    st.sidebar.download_button(
        label="💾 ログをJSONLで保存（控え）",
        data=jsonl_text.encode("utf-8"),
        file_name=f"dialogue_log_{get_session_id()}.jsonl",
        mime="application/jsonl",
        use_container_width=True,
    )

if st.session_state.get("log_errors"):
    st.sidebar.error(f"送信エラー: {st.session_state['log_errors'][-1]}")

st.sidebar.markdown("---")
st.sidebar.caption(SUPPORT_INFO)

# ==========================================
# メイン画面の表示切り替え
# ==========================================
if selected_page == "1. 前提テスト":
    render_google_form("前提テスト", "https://docs.google.com/forms/d/e/1FAIpQLSfxyisx56_6kcihFtH9J6FbfECjDk3RImyClbOAh6DMJtx98w/viewform")

elif selected_page == "2. 事前アンケート":
    render_google_form("事前アンケート", "https://docs.google.com/forms/d/e/1FAIpQLSdbfU0T8ApPMXUxR_EeArMVKfDsmmE1IwOGbYl0jT0FFs0tqg/viewform")

elif selected_page == "3. 事前テスト":
    render_google_form("事前テスト", "https://docs.google.com/forms/d/e/1FAIpQLSeN1yn5sRD1x0ZBb6aceJj_JN2lFGnfW6eA_-aWbj67cJJVlQ/viewform")

elif selected_page == "5. 事後テスト":
    render_google_form("事後テスト", "https://docs.google.com/forms/d/e/1FAIpQLSf4SzNodrIrS5XPhbZNi3q0c3sO0Ech8DXysQfvqQvmhV99Eg/viewform")

elif selected_page == "6. 事後アンケート":
    render_google_form("事後アンケート", "https://docs.google.com/forms/d/e/1FAIpQLSdIhzeEhALeh35DB9sae25JgLGnbfhaQU6hAx7TdHIW0SSdeQ/viewform")

elif selected_page == "4. AI生徒の対話（メイン）":
    st.header("🏫 AI生徒との金融教育ロールプレイ")

    top_col1, top_col2 = st.columns([3, 1])
    with top_col1:
        selected_q_key = st.selectbox(
            "取り組むテーマを選んでください",
            options=list(QUESTIONS.keys()),
            format_func=lambda x: QUESTIONS[x],
        )
    with top_col2:
        st.write("")
        st.write("")
        reset_clicked = st.button("🔄 会話をリセット", use_container_width=True)

    st.caption("先生として、生徒の勘違い（ミスコンセプション）を対話で丁寧に正してあげてください。")

    # チャットの初期化＆問題切り替え処理
    q_changed = "current_q" not in st.session_state or st.session_state.current_q != selected_q_key
    if q_changed or reset_clicked:
        if st.session_state.get("messages"):
            post_log_to_sheets(
                st.session_state.get("current_q", selected_q_key),
                "reset_or_switch",
            )
        st.session_state.current_q = selected_q_key
        st.session_state.messages = []
        st.session_state.scroll_seq = st.session_state.get("scroll_seq", 0) + 1

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.7,
        )
        st.session_state.chat_session = st.session_state.client.chats.create(
            model=MODEL_NAME,
            config=config,
        )

    scroll_to_top(f"{selected_q_key}_{st.session_state.get('scroll_seq', 0)}")

    # 選択された問題に対応する画像を表示する（初期は折りたたんで縦伸びを防止）
    loaded_images, missing_paths = load_available_images(selected_q_key)
    if missing_paths:
        missing_str = ", ".join(str(p) for p in missing_paths)
        st.warning(f"画像ファイルが見つかりません。パス（{missing_str}）を確認してください。")

    if loaded_images:
        with st.expander(
            f"👀 本時の指導用図解資料を見る（{len(loaded_images)}枚）",
            expanded=False,
        ):
            img_cols = st.columns(min(len(loaded_images), 2))
            for i, (_, img) in enumerate(loaded_images):
                with img_cols[i % len(img_cols)]:
                    st.image(img, use_container_width=True)
            if selected_q_key == "Q5" and len(loaded_images) > 1:
                st.caption("※Q5では金利タイプの図解に加え、ストック・フローと返済方式の比較図（q5_loan2）も参照できます。")

    # 図解表示エリアの直下に自己採点できる簡易版確認テストを配置
    render_self_quiz(selected_q_key)

    # 会話の開始トリガー（未開始時は目立つ位置に表示）
    if len(st.session_state.messages) == 0:
        if st.button(f"▶ {QUESTIONS[selected_q_key]}の授業を開始する", type="primary"):
            with st.spinner("生徒が質問に来ています..."):
                hidden_prompt = (
                    f"先生が来ました。あなたは提示された図解資料を事前に見ています。"
                    f"{selected_q_key}の質問から始めてください。"
                )
                payload = [hidden_prompt] + [img for _, img in loaded_images]
                response = st.session_state.chat_session.send_message(payload)
                st.session_state.messages.append({"role": "assistant", "content": response.text})
                post_log_to_sheets(selected_q_key, "start")
                st.session_state.scroll_seq = st.session_state.get("scroll_seq", 0) + 1
            st.rerun()

    # これまでの会話履歴を表示
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # ユーザーからの入力と応答
    if prompt := st.chat_input("先生として、生徒にメッセージを送る"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("AI生徒が考えています..."):
                response = st.session_state.chat_session.send_message(prompt)
                st.markdown(response.text)

        st.session_state.messages.append({"role": "assistant", "content": response.text})
        is_rubric_end = "---" in response.text and "ルーブリック評価" in response.text
        post_log_to_sheets(
            selected_q_key,
            "rubric_end" if is_rubric_end else "turn",
        )

        
