"""Streamlit UI (task D5): login, streamed chat, citations with page numbers, 👍/👎 feedback.

    uv run --extra ui streamlit run ui/app.py      # API at API_BASE_URL (default :8001)

Each answer shows its [n] citations as expandable cards: document title, page range, heading
and the cited passage. Refusals are shown as a warning with the reason. Feedback goes to
``POST /chat/feedback`` (stored on the message and sent to Langfuse as a score).
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api_client import ApiClient, ApiError, ConversationStarted  # noqa: E402

from docmind.generation.schemas import AnswerResult, FinalEvent, TokenEvent  # noqa: E402

API_URL = os.environ.get("API_BASE_URL", "http://localhost:8001")
DEMO_ACCOUNTS = [
    "hr1@docmind.local",
    "finance1@docmind.local",
    "eng1@docmind.local",
    "admin@docmind.local",
]
REFUSAL_TEXT = {
    "low_retrieval_score": "Không tìm thấy đoạn tài liệu đủ liên quan trong phạm vi bạn được xem.",
    "not_answerable": "Các đoạn tìm được không đủ căn cứ để trả lời.",
    "no_context": "Không có tài liệu nào trong phạm vi quyền của bạn khớp với câu hỏi.",
}
CONFIDENCE = {"high": "cao", "medium": "trung bình", "low": "thấp"}

st.set_page_config(page_title="Veriscroll", page_icon="📄", layout="wide")


# --------------------------------------------------------------------------- state


def _state() -> Any:
    s = st.session_state
    s.setdefault("token", None)
    s.setdefault("user", None)
    s.setdefault("messages", [])  # {"role", "content", "result"?: AnswerResult}
    s.setdefault("conversation_id", None)
    s.setdefault("feedback", {})  # message index -> +1 / -1
    return s


def _client() -> ApiClient:
    return ApiClient(API_URL, token=_state().token)


def _new_conversation() -> None:
    s = _state()
    s.messages, s.conversation_id, s.feedback = [], None, {}


def _logout() -> None:
    s = _state()
    s.token, s.user = None, None
    _new_conversation()


# --------------------------------------------------------------------------- rendering


def _with_markers(text: str) -> str:
    """Make [n] citation markers stand out; adjacent ones ("[1][5]") share one bold run."""
    return re.sub(r"((?:\[\d+\])+)", r"**\1**", text)


def _pages(start: int, end: int) -> str:
    return f"trang {start}" if start == end else f"trang {start}–{end}"


def render_result(result: AnswerResult) -> None:
    if not result.answerable:
        reason = REFUSAL_TEXT.get(result.refusal_reason or "", "")
        st.warning(f"{result.answer}\n\n{reason}".strip())
    for c in result.citations:
        label = f"[{c.n}] {c.title} · {_pages(c.page_start, c.page_end)}"
        with st.expander(label):
            if c.heading_path:
                st.caption(" › ".join(c.heading_path))
            st.markdown(c.snippet)
    bits = [f"{result.latency_ms / 1000:.1f} s", f"độ tin cậy {CONFIDENCE[result.confidence]}"]
    if result.usage.cost_usd:
        bits.append(f"${result.usage.cost_usd:.4f}")
    if result.config_name:
        bits.append(result.config_name)
    st.caption(" · ".join(bits))


def render_feedback(index: int) -> None:
    s = _state()
    if s.conversation_id is None:
        return
    choice = st.feedback("thumbs", key=f"fb-{s.conversation_id}-{index}")
    if choice is None:
        return
    value = 1 if choice == 1 else -1
    if s.feedback.get(index) == value:
        return
    try:
        _client().feedback(s.conversation_id, value)
        s.feedback[index] = value
        st.toast("Đã ghi nhận phản hồi, cảm ơn bạn!")
    except ApiError as exc:
        st.toast(f"Không gửi được phản hồi ({exc.status}).")


def render_history() -> None:
    msgs = _state().messages
    last_assistant = max((i for i, m in enumerate(msgs) if m["role"] == "assistant"), default=-1)
    for i, m in enumerate(msgs):
        with st.chat_message(m["role"]):
            if m["role"] == "assistant" and m.get("result") is not None:
                result: AnswerResult = m["result"]
                if result.answerable:
                    st.markdown(_with_markers(result.answer))
                render_result(result)
                if i == last_assistant:  # the API rates the latest answer
                    render_feedback(i)
            else:
                st.markdown(m["content"])


# --------------------------------------------------------------------------- pages


def login_page() -> None:
    st.title("📄 Veriscroll")
    st.write("Hỏi đáp tài liệu nội bộ, có trích dẫn tới trang và phân quyền theo phòng ban.")
    with st.form("login"):
        email = st.text_input("Email", value=DEMO_ACCOUNTS[0])
        password = st.text_input("Mật khẩu", type="password")
        submitted = st.form_submit_button("Đăng nhập", type="primary")
    st.caption("Tài khoản demo: " + ", ".join(f"`{a}`" for a in DEMO_ACCOUNTS))
    if submitted:
        try:
            info = _client().login(email.strip(), password)
        except ApiError as exc:
            st.error("Sai email hoặc mật khẩu." if exc.status == 401 else str(exc))
            return
        except Exception as exc:
            st.error(f"Không kết nối được API ở {API_URL}: {exc}")
            return
        s = _state()
        s.token = info.token
        s.user = {"email": info.email, "departments": info.departments, "admin": info.is_admin}
        _new_conversation()
        st.rerun()


def sidebar() -> None:
    s = _state()
    user = s.user or {}
    with st.sidebar:
        st.subheader("Veriscroll")
        st.write(f"**{user.get('email', '')}**")
        depts = ", ".join(user.get("departments") or []) or "chỉ tài liệu công khai"
        st.caption(f"Phòng ban: {depts}" + (" · admin" if user.get("admin") else ""))
        c1, c2 = st.columns(2)
        c1.button("Hỏi mới", on_click=_new_conversation, use_container_width=True)
        c2.button("Đăng xuất", on_click=_logout, use_container_width=True)
        with st.expander("Tài liệu bạn được xem"):
            try:
                docs = _client().documents()
            except ApiError as exc:
                if exc.status == 401:
                    _logout()
                    st.rerun()
                st.caption(f"Không tải được danh sách ({exc.status}).")
                docs = []
            except Exception:
                st.caption("API chưa sẵn sàng.")
                docs = []
            for d in docs:
                scope = d.get("department") or "công khai"
                st.markdown(f"- {d.get('title')} · _{scope}_")


def ask(query: str) -> None:
    s = _state()
    s.messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)
    with st.chat_message("assistant"):
        final: dict[str, AnswerResult] = {}

        def tokens() -> Any:
            for item in _client().chat_stream(query, s.conversation_id):
                if isinstance(item, ConversationStarted):
                    s.conversation_id = item.conversation_id
                elif isinstance(item, TokenEvent):
                    yield item.text
                elif isinstance(item, FinalEvent):
                    final["result"] = item.result

        try:
            with st.spinner("Đang tìm trong tài liệu..."):
                streamed = st.write_stream(tokens())
        except ApiError as exc:
            if exc.status == 401:
                _logout()
                st.rerun()
            st.error(f"Lỗi API ({exc.status}): {exc.detail}")
            s.messages.pop()
            return
        except Exception as exc:
            st.error(f"Không kết nối được API: {exc}")
            s.messages.pop()
            return
        result = final.get("result")
        if result is None:
            st.error("API không trả về kết quả cuối.")
            return
        if not streamed and result.answerable:
            st.markdown(_with_markers(result.answer))
        render_result(result)
    s.messages.append({"role": "assistant", "content": result.answer, "result": result})
    st.rerun()  # redraw through render_history so the feedback widget appears


def chat_page() -> None:
    sidebar()
    st.title("Hỏi tài liệu nội bộ")
    if not _state().messages:
        st.caption(
            "Ví dụ: *Nhân viên chính thức có bao nhiêu ngày phép năm?* · *Được deploy "
            "production vào những ngày nào?*"
        )
    render_history()
    query = st.chat_input("Đặt câu hỏi về quy định, quy trình, chính sách...")
    if query:
        ask(query.strip())


def main() -> None:
    if _state().token is None:
        login_page()
    else:
        chat_page()


main()
