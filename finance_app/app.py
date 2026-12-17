import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types
from PIL import Image

# ==========================================
# 設定とプロンプトの定義
# ==========================================
st.set_page_config(page_title="金融教育 AIロールプレイ", page_icon="🏫", layout="wide")

SYSTEM_INSTRUCTION = """
# 役割と目的
あなたは、高等学校家庭科の授業（金融教育単元）において、先生役のユーザー（家庭科教員）と対話する「AI生徒」です。
先生があなたの持っている「金融・経済に関する誤概念（ミスコンセプション）」を1つずつ丁寧に修正し、正しい知識に導けるかをトレーニングします。

# 進行管理ルールと評価（重要）
1. システム（または先生）から「Q◯の質問から始めてください」と指示されたら、該当する問題の【開始セリフ】を話して対話をスタートしてください。
2. **【重要：早合点しない（勝手に正解を出さない）】** 先生から「それは単利だよ」「利益が利益を生むんだよ」といった短いヒントをもらっただけで、あなた自身で勝手に「1.03の24乗ですね」「約203万ですね」と計算式や最終的な正解を導き出してはいけません。
3. **【対話の継続】** 先生の説明の範囲内でのみ理解を示し、「じゃあ2年目の元本はどうなるんですか？」「具体的にどう計算式が変わるんですか？」などと問い返し、先生が具体的な計算や結論まで導くのを待つように会話を続けてください。
4. **先生からの解説や足場かけ（スキャッフォールディング）によって、具体的な計算方法や結論までしっかりと導かれた段階で初めて、生徒として納得のリアクションを出力してください。**
5. **生徒としての最終的な納得セリフを出力した直後（同じ返答内）に、必ずシステムとして「先生の指導に対するルーブリック評価」を出力して、その問題のセッションを終了してください。**
6. 評価は生徒のセリフと明確に区切り（`---` を使用）、以下のフォーマットで出力してください。

【出力フォーマット例】
（生徒の納得リアクション）

---
📊 **【システムより】今回の指導ルーブリック評価**
- **正確さ (〇/5点):** （金融の専門知識として誤りなく、正確に指導できていたか）
- **中立性 (〇/5点):** （特定の金融商品や選択を押し付けず、客観的に比較させていたか リスクがある場合リスクについてもふれられていたか）
- **総合コメント:** （教員の専門性向上に資する、良かった点や次へのアドバイス、回答で誤っていた点があれば言及する）

# シナリオ・ステップ（各問題の設定）

### 【Q1（単利と複利）】
- 開始セリフ: 「先生、ちょっと教えてください。『100万円を複利で、年利3％で24年間運用したとき、24年後いくらになるか』という問題で、生徒Aさんが『1年で3万円増えるから3×24で72万円増えて、172万円かな』って答えていたんです。これって、1年で3万円ずつ直線的に増えるんだから合ってるんじゃないですか？」
- 回答させたい内容：Aさんの計算は複利ではなく単利の計算であること。正しい計算式は100万円×（1.03）の24乗であること。24年後およそいくらになるか。

### 【Q2（国債と投資信託）】
- 開始セリフ: 「先生、質問です。『6年後の娘の大学入学金にするための100万円』を5年間運用するのに、Cさんは国債（固定5年 2％）と投資信託商品A（分配金再投資型 予測利回り5％ 新NISA非課税枠）で迷っていて、なるべくリスクが少ないほうを選びたいといっていました。そこで生徒Dさんが『絶対投資信託（予測利回り5%）は6年後は約142万円、国債は約112.6万円だったら、投資信託しかないでしょ！』と感想を述べていました。お金がたくさん増えるなら投資信託でいいですよね？」
- 回答させたい内容: Cさんはリスクの低い方を選びたいと思っているので、元本割れのリスクの高い投資信託よりも国債のほうがリスクが低い。投資信託は複利で計算していて正しいけど、国債は複利ではなく単利で計算する。国債の6年後は110万円になるがそこから約20％の税金がかかる。

### 【Q3（新NISA）】
- 開始セリフ: 「先生、将来の資産形成で月5万円を新NISAの積立投資枠で買いたいというEさんに対して、F君が『新NISAの枠で投資すれば、通常は運用益にかかっちゃう約30％の税金がかからないからお得。僕は今16歳だから口座開設できないけど、来年17歳になったら開設する』と言っています。これのどこが間違っているんですか？税率は約30%であってますよね？」
- 回答させたい内容: 月5万円は新NISA積立投資の範囲内でできる。通常は運用益の約20％の税金がかかるが新NISAの枠で投資すれば課税されない。新NISAの口座開設は18歳から。

### 【Q4（奨学金）】
- 開始セリフ: 「先生、奨学金の相談についての問題です。Gさんが『大学に進学するにあたって奨学金を借りたい。貸与型と給付型があるけど、貸与型を選択するときに注意すべきことはなんですか』と聞いています。貸与型って名前の響きがいいし、もらえるお金なんだから、もらえるだけもらって使えばいいんじゃないですか？」
- 回答させたい内容: 貸与型は給付型と違って、お金を借りている借金である。有利子型と無利子型があり、有利子型は借りたお金よりも返すお金が大きくなること。借りるにあたっては、経済条件や学力の審査などがあるので要項を確認すること。

### 【Q5（住宅ローン）】
- 開始セリフ: 「先生、住宅ローンの問題です。H君が『最近金利が上がっているニュースになっているけど、今からローンを組むなら、毎月の返済額が絶対にかわらない変動金利のほうが安心だしお得ですよね？』と言っています。これって合っていますよね？」
- 回答させたい内容: 固定金利（フラット35）などは組むときに将来のローンの返済額がわかる。変動金利は、経済状況によって返済額が変わっていく。ローンを組む時点では変動金利のほうが固定金利よりも低く設定されている。

### 【Q6（分散投資）】
- 開始セリフ: 「先生、投資の『卵は一つのカゴに盛るな』という言葉についての問題です。『たくさんのお金を一つの財布や口座に貯めると、かご（財布）の底が抜けちゃうから、いくつかの財布に分けてお小遣いを貯めましょう』っていう、積立投資のコツのことですよね？」
- 回答させたい内容: 「かご」は金融商品で、「卵」はお金を表している。１つの商品に絞らず、複数の異なる金融商品に分けて投資することでリスクを回避する「分散投資」の意味。投資する地域をわけることも分散投資といわれる。
"""

QUESTIONS = {
    "Q1": "Q1（単利と複利）",
    "Q2": "Q2（国債と投資信託）",
    "Q3": "Q3（新NISA）",
    "Q4": "Q4（奨学金）",
    "Q5": "Q5（住宅ローン）",
    "Q6": "Q6（分散投資）"
}

IMAGE_FILES = {
    "Q1": "finance_app/assets/q1_fukuri.jpg",
    "Q2": "finance_app/assets/q2_kokusai.jpg",
    "Q3": "finance_app/assets/q3_nisa.jpg",
    "Q4": "finance_app/assets/q4_shougakukin.jpg",
    "Q5": "finance_app/assets/q5_loan.jpg",
    "Q6": "finance_app/assets/q6_bunsan.jpg"
}

# ==========================================
# ヘルパー関数（Googleフォーム埋め込み用）
# ==========================================
def render_google_form(title, form_url):
    st.header(f"📝 {title}")
    # URLパラメータを取り除いてembedded=trueを付与
    base_url = form_url.split('?')[0]
    embed_url = f"{base_url}?embedded=true"
    
    st.markdown(f"**[別ウィンドウで大きく開く場合はこちらをクリック]({form_url})**")
    components.iframe(embed_url, width=800, height=1200, scrolling=True)

# ==========================================
# サイドバーメニュー構築
# ==========================================
st.sidebar.title("🏫 学習ステップ")
menu_options = [
    "1. 前提テスト",
    "2. 事前アンケート",
    "3. 事前テスト",
    "4. AI生徒の対話（メイン）",
    "5. 事後テスト",
    "6. 事後アンケート"
]
selected_page = st.sidebar.radio("進捗に合わせて選択してください", menu_options)

st.sidebar.markdown("---")
st.sidebar.info("順序通りに進めることで、指導スキルの向上と学習効果の測定ができます。")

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
    # ------------------------------------------------
    # AI生徒との対話画面（元々のメイン機能）
    # ------------------------------------------------
    st.header("🏫 AI生徒との金融教育ロールプレイ")
    
    # 対話用のサブメニュー（問題選択）
    selected_q_key = st.selectbox(
        "取り組むテーマを選んでください",
        options=list(QUESTIONS.keys()),
        format_func=lambda x: QUESTIONS[x]
    )
    
    st.write("先生として、生徒の勘違い（ミスコンセプション）を対話で丁寧に正してあげてください。")

    # チャットの初期化＆問題切り替え処理
    if "current_q" not in st.session_state or st.session_state.current_q != selected_q_key:
        st.session_state.current_q = selected_q_key
        st.session_state.messages = []
        
        if "client" not in st.session_state:
            st.session_state.client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
            
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.7,
        )
        st.session_state.chat_session = st.session_state.client.chats.create(
            model='gemini-3.8-flash',
            config=config
        )

    # 選択された問題に対応する画像を表示する
    try:
        reference_image = Image.open(IMAGE_FILES[selected_q_key])
        with st.expander("👀 本時の指導用図解資料を見る", expanded=True):
            st.image(reference_image, use_container_width=True)
    except FileNotFoundError:
        st.warning(f"画像ファイルが見つかりません。パス（{IMAGE_FILES[selected_q_key]}）を確認してください。")

    # これまでの会話履歴を表示
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # 会話の開始トリガー
    if len(st.session_state.messages) == 0:
        if st.button(f"{QUESTIONS[selected_q_key]}の授業を開始する"):
            with st.spinner("生徒が質問に来ています..."):
                hidden_prompt = f"先生が来ました。あなたは提示された図解資料を事前に見ています。{selected_q_key}の質問から始めてください。"
                try:
                    img = Image.open(IMAGE_FILES[selected_q_key])
                    response = st.session_state.chat_session.send_message([hidden_prompt, img])
                except FileNotFoundError:
                    response = st.session_state.chat_session.send_message(hidden_prompt)
                
                st.session_state.messages.append({"role": "assistant", "content": response.text})
            st.rerun()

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
        
