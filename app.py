import streamlit as st
from agent_runner import stream_agent

st.set_page_config(page_title="Code Review Agent", layout="wide")
st.title("🤖 C-R-A")


def init_session_state():
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []


init_session_state()

with st.sidebar:
    st.header("配置")
    language = st.selectbox("语言", ["Python", "Java", "Go", "JavaScript"], index=0)
    detail_level = st.slider("详细程度", 1, 5, 2)
    model = st.selectbox("模型", ["Doubao-Seed-2.0-Code","Kimi-K2.5","Doubao-Seed-2.0-pro","GLM-4.7"], index=0)
    focus_areas = st.multiselect(
        "关注点",
        ["逻辑错误", "性能", "安全", "可维护性", "可读性"],
        default=["逻辑错误", "性能"]
    )

    if st.button("清空对话"):
        st.session_state.chat_history = []
        st.rerun()

st.caption("你的专属代码审查员~  累了就歇歇吧~")

# 展示历史消息
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ChatGPT 风格输入框
user_input = st.chat_input(" 有问题，尽管问...")

if user_input:
    # 先显示用户消息
    st.session_state.chat_history.append({
        "role": "user",
        "content": user_input
    })

    with st.chat_message("user"):
        st.markdown(user_input)

    # assistant 流式输出
    with st.chat_message("assistant"):
        status_area = st.container()  # 工具状态展示区域
        placeholder = st.empty()       # LLM 输出区域
        full_text = ""

    try:
        chunk_iter = stream_agent(
            user_input=user_input,
            language=language,
            focus_areas=focus_areas,
            detail_level=detail_level,
            model=model,
            history=st.session_state.chat_history[:-1],
        )

        status_messages = []

        for chunk in chunk_iter:
            if not chunk:
                continue

            # 结构化消息
            if isinstance(chunk, dict):
                msg_type = chunk.get("type", "token")
                text = chunk.get("text", "")

                if msg_type == "status":
                    status_messages.append(text)
                    with status_area:
                        st.info(" → ".join(status_messages))
                elif msg_type == "token":
                    full_text += text
                    placeholder.markdown(full_text + "▌")
            else:
                # 向后兼容：纯字符串
                full_text += str(chunk)
                placeholder.markdown(full_text + "▌")

        placeholder.markdown(full_text)

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": full_text
        })

    except Exception as e:
        error_text = f"运行失败：{e}"
        placeholder.error(error_text)
        st.session_state.chat_history.append({
            "role": "assistant",
            "content": error_text
        })