import io
import fitz  # PyMuPDF
import streamlit as st
from PIL import Image

st.set_page_config(page_title="Local PDF Signer", layout="wide")
st.title("Local PDF Signer (100% Offline)")
st.caption("Runs entirely on your machine. Files never leave your PC.")


def make_transparent(img: Image.Image, threshold: int = 220) -> bytes:
    """Removes white/near-white background from a signature image."""
    img = img.convert("RGBA")
    datas = img.getdata()
    new_data = []
    for r, g, b, a in datas:
        if r > threshold and g > threshold and b > threshold:
            new_data.append((255, 255, 255, 0))
        else:
            new_data.append((r, g, b, a))
    img.putdata(new_data)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def sign_pdf_bytes(
    pdf_bytes: bytes,
    sig_bytes: bytes,
    x_pct: float,
    y_pct: float,
    width_pt: float,
    page_mode: str = "last",
    custom_page: int = 1,
) -> tuple[bytes, int]:
    """Inserts signature onto the chosen page and returns (new_pdf_bytes, page_index)."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if page_mode == "last":
        page_idx = len(doc) - 1
    elif page_mode == "first":
        page_idx = 0
    else:
        page_idx = max(0, min(custom_page - 1, len(doc) - 1))

    page = doc[page_idx]
    page_w, page_h = page.rect.width, page.rect.height

    sig_img = Image.open(io.BytesIO(sig_bytes))
    aspect = sig_img.height / sig_img.width
    height_pt = width_pt * aspect

    x0 = (x_pct / 100.0) * (page_w - width_pt)
    y0 = (y_pct / 100.0) * (page_h - height_pt)
    rect = fitz.Rect(x0, y0, x0 + width_pt, y0 + height_pt)

    page.insert_image(rect, stream=sig_bytes, overlay=True)

    out = io.BytesIO()
    doc.save(out, deflate=True)
    doc.close()
    return out.getvalue(), page_idx


# --- Sidebar: All Controls ---
with st.sidebar:
    st.header("1. Upload Files")
    pdf_files = st.file_uploader(
        "Upload PDF(s)", type=["pdf"], accept_multiple_files=True
    )
    sig_file = st.file_uploader(
        "Upload Signature (PNG/JPG)", type=["png", "jpg", "jpeg"]
    )

    st.header("2. Global Signature Settings")
    remove_bg = st.checkbox("Remove white background", value=True)
    threshold = st.slider("Background threshold", 150, 250, 220, disabled=not remove_bg)
    width_pt = st.slider("Signature Width (pt) — Shared", 40, 250, 110, 2)

    st.header("3. Page Selection")
    page_mode = st.selectbox(
        "Page to sign",
        options=["last", "first", "custom"],
        format_func=lambda x: {
            "last": "Last Page (Best for Invoices)",
            "first": "First Page",
            "custom": "Specific Page Number",
        }[x],
    )
    custom_page = 1
    if page_mode == "custom":
        custom_page = st.number_input("Page number", min_value=1, value=1, step=1)

    selected_file = None
    if pdf_files:
        st.header("4. Placement for This PDF")
        preview_names = [f.name for f in pdf_files]
        selected_name = st.selectbox("Select PDF", preview_names)
        selected_file = next(f for f in pdf_files if f.name == selected_name)

        x_pct = st.slider(
            "Horizontal Position (X %)",
            0.0,
            100.0,
            82.0,
            0.5,
            key=f"x_{selected_name}",
        )
        y_pct = st.slider(
            "Vertical Position (Y %)",
            0.0,
            100.0,
            86.0,
            0.5,
            key=f"y_{selected_name}",
        )


# --- Main Area: Live Preview & Single Download ---
if selected_file and sig_file:
    raw_sig = Image.open(sig_file)
    if remove_bg:
        sig_bytes = make_transparent(raw_sig, threshold=threshold)
    else:
        buf = io.BytesIO()
        raw_sig.save(buf, format="PNG")
        sig_bytes = buf.getvalue()

    signed_pdf_bytes, p_idx = sign_pdf_bytes(
        selected_file.getvalue(),
        sig_bytes,
        x_pct,
        y_pct,
        width_pt,
        page_mode,
        custom_page,
    )

    out_name = selected_file.name.replace(".pdf", "_signed.pdf")
    col_title, col_dl = st.columns([3, 1])
    with col_title:
        st.subheader(f"Live Preview — {selected_file.name} (Page {p_idx + 1})")
    with col_dl:
        st.download_button(
            label="Download Signed PDF",
            data=signed_pdf_bytes,
            file_name=out_name,
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )

    preview_doc = fitz.open(stream=signed_pdf_bytes, filetype="pdf")
    pix = preview_doc[p_idx].get_pixmap(dpi=150)
    preview_doc.close()

    st.image(pix.tobytes("png"), use_container_width=True)
else:
    st.info("Upload your PDF(s) and signature image in the sidebar to begin.")