
import streamlit as st
import pandas as pd
import hashlib
import uuid
import json
import qrcode
import sys
import time

from datetime import datetime, timezone
from pathlib import Path
from copy import deepcopy
from io import BytesIO
from xml.sax.saxutils import escape
from importlib.metadata import version

from PIL import Image as PILImage
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    LongTable,
    TableStyle,
    Image
)

# =========================================
# 1. APPLICATION CONFIGURATION
# =========================================

st.set_page_config(
    page_title="Copyright Ledger",
    page_icon="©️",
    layout="wide",
    initial_sidebar_state="expanded"
)

VERSION = "3.6"

CATEGORIES = [
    "Photography",
    "Video",
    "Music",
    "Digital Artwork",
    "Written Content",
    "Other"
]

FORMATS = [
    "jpg", "jpeg", "png", "pdf",
    "mp4", "mp3", "wav", "docx", "txt"
]

SORT_OPTIONS = [
    "Newest First",
    "Oldest First",
    "Work Title A-Z",
    "Work Title Z-A",
    "Creator Name A-Z",
    "Creator Name Z-A"
]

MAX_BYTES = 20 * 1024 * 1024
TOTAL_BYTES = 100 * 1024 * 1024
GENESIS_PREVIOUS_HASH = "0" * 64

# =========================================
# 2. MODERN RESPONSIVE UI
# =========================================

st.markdown(
    """
    <style>
    .block-container {
        max-width: 1500px;
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    [data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,0.25);
        border-radius: 14px;
        padding: 16px;
        min-height: 105px;
    }

    [data-testid="stMetricValue"] {
        font-weight: 700;
        font-size: clamp(1.2rem, 3vw, 2rem);
    }

    [data-testid="stSidebar"] {
        border-right: 1px solid rgba(128,128,128,0.2);
    }

    [data-testid="stSidebar"] .stRadio label {
        padding: 5px 0;
    }

    .stButton button,
    .stDownloadButton button {
        border-radius: 9px;
        min-height: 42px;
        font-weight: 500;
    }

    [data-testid="stDataFrame"] {
        border-radius: 10px;
        overflow: hidden;
    }

    h1, h2, h3 {
        letter-spacing: -0.025em;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }

        [data-testid="stMetric"] {
            padding: 10px;
            min-height: 85px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True
)

# =========================================
# 3. GENERAL UTILITIES
# =========================================

def current_timestamp():
    return datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )


def export_timestamp():
    return datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )


def generate_fingerprint(file_bytes):
    return hashlib.sha256(file_bytes).hexdigest()


def get_record_fingerprint(record):
    return record.get("sha256") or generate_fingerprint(
        record.get("file_bytes", b"")
    )


def is_valid_sha256(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(c in "0123456789abcdef" for c in value)
    )


def find_duplicate(records, fingerprint):
    return next(
        (
            record for record in records
            if get_record_fingerprint(record) == fingerprint
        ),
        None
    )


def validate_file(uploaded):
    if uploaded is None:
        return "Please upload a digital file."

    extension = Path(uploaded.name).suffix.lower().lstrip(".")

    if extension not in FORMATS:
        return "Unsupported file format."

    if uploaded.size == 0:
        return "The uploaded file is empty."

    if uploaded.size > MAX_BYTES:
        return "The file exceeds the 20 MB limit."

    return None


def generate_certificate_id(record):
    return "CERT-" + record["registration_id"].upper()


def show_metrics(items):
    columns = st.columns(len(items))

    for column, item in zip(columns, items):
        column.metric(item[0], item[1])


def show_dataframe(dataframe):
    st.dataframe(
        dataframe,
        width="stretch",
        hide_index=True
    )


# =========================================
# 4. BLOCKCHAIN ENGINE
# =========================================

def calculate_block_hash(block):
    content = {
        key: block[key]
        for key in [
            "index",
            "timestamp",
            "block_type",
            "data",
            "previous_hash"
        ]
    }

    serialized = json.dumps(
        content,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    )

    return generate_fingerprint(
        serialized.encode("utf-8")
    )


def create_block(index, block_type, data, previous_hash):
    block = {
        "index": index,
        "timestamp": current_timestamp(),
        "block_type": block_type,
        "data": deepcopy(data),
        "previous_hash": previous_hash
    }

    block["hash"] = calculate_block_hash(block)

    return block


def create_genesis_block():
    return create_block(
        0,
        "Genesis",
        {
            "message": "Copyright Ledger Genesis Block",
            "system": "Digital Media Protection System",
            "version": VERSION
        },
        GENESIS_PREVIOUS_HASH
    )


def prepare_block_data(record):
    fields = [
        "registration_id",
        "sha256",
        "creator",
        "title",
        "category",
        "description",
        "file_name",
        "file_type",
        "file_size",
        "declaration",
        "registration_time"
    ]

    return {
        field: record.get(field)
        for field in fields
    }


def create_registration_block(record, blockchain):
    return create_block(
        len(blockchain),
        "Registration",
        prepare_block_data(record),
        blockchain[-1]["hash"]
    )


def find_registration_block(
    registration_id,
    blockchain=None
):
    if blockchain is None:
        blockchain = st.session_state.blockchain

    for block in blockchain:
        if (
            isinstance(block, dict)
            and block.get("block_type") == "Registration"
            and isinstance(block.get("data"), dict)
            and block["data"].get("registration_id")
            == registration_id
        ):
            return block

    return None


# =========================================
# 5. BLOCKCHAIN INTEGRITY VALIDATION
# =========================================

def validate_blockchain(blockchain):
    results = []

    if not isinstance(blockchain, list) or not blockchain:
        return {
            "is_valid": False,
            "total_blocks": 0,
            "valid_blocks": 0,
            "invalid_blocks": 0,
            "results": [],
            "chain_errors": [
                "Missing or invalid blockchain."
            ]
        }

    for position, block in enumerate(blockchain):
        errors = []
        recalculated = ""
        expected_previous = ""

        checks = {
            "Structure": False,
            "Block Index": False,
            "Block Type": False,
            "Genesis": None,
            "Previous Hash": False,
            "Current Hash": False
        }

        if not isinstance(block, dict):
            block = {}
            errors.append("Invalid block structure.")

        required = [
            "index",
            "timestamp",
            "block_type",
            "data",
            "previous_hash",
            "hash"
        ]

        checks["Structure"] = (
            all(key in block for key in required)
            and isinstance(block.get("data"), dict)
            and isinstance(block.get("timestamp"), str)
            and bool(block.get("timestamp"))
            and is_valid_sha256(block.get("hash"))
            and is_valid_sha256(block.get("previous_hash"))
        )

        checks["Block Index"] = (
            type(block.get("index")) is int
            and block.get("index") == position
        )

        expected_type = (
            "Genesis" if position == 0
            else "Registration"
        )

        checks["Block Type"] = (
            block.get("block_type") == expected_type
        )

        if position == 0:
            expected_previous = GENESIS_PREVIOUS_HASH

            data = block.get("data", {})

            checks["Genesis"] = (
                isinstance(data, dict)
                and data.get("message")
                == "Copyright Ledger Genesis Block"
                and data.get("system")
                == "Digital Media Protection System"
                and isinstance(data.get("version"), str)
                and bool(data.get("version"))
                and block.get("index") == 0
                and block.get("block_type") == "Genesis"
            )

        else:
            previous = blockchain[position - 1]

            if isinstance(previous, dict):
                expected_previous = previous.get("hash", "")

        checks["Previous Hash"] = (
            is_valid_sha256(expected_previous)
            and block.get("previous_hash") == expected_previous
        )

        try:
            recalculated = calculate_block_hash(block)

            checks["Current Hash"] = (
                block.get("hash") == recalculated
            )

        except Exception:
            checks["Current Hash"] = False

        for name, status in checks.items():
            if status is False:
                errors.append(
                    name + " validation failed."
                )

        results.append({
            "position": position,
            "index": block.get("index", position),
            "block_type": block.get("block_type", "Unknown"),
            "is_valid": not errors,
            "checks": checks,
            "errors": errors,
            "stored_hash": block.get("hash", ""),
            "recalculated_hash": recalculated,
            "stored_previous_hash": block.get(
                "previous_hash", ""
            ),
            "expected_previous_hash": expected_previous
        })

    valid = sum(
        result["is_valid"] for result in results
    )

    return {
        "is_valid": valid == len(blockchain),
        "total_blocks": len(blockchain),
        "valid_blocks": valid,
        "invalid_blocks": len(blockchain) - valid,
        "results": results,
        "chain_errors": []
    }


# =========================================
# 6. SAFE TAMPERING SIMULATION
# =========================================

def simulate_tampering(
    blockchain,
    block_position,
    field,
    modified_value
):
    if not isinstance(blockchain, list):
        raise ValueError("Invalid blockchain.")

    if not 0 < block_position < len(blockchain):
        raise ValueError(
            "Select a registration block."
        )

    if field not in [
        "creator", "title", "description"
    ]:
        raise ValueError(
            "Unsupported tampering field."
        )

    copied_chain = deepcopy(blockchain)

    block = copied_chain[block_position]

    if block.get("block_type") != "Registration":
        raise ValueError(
            "Only registration blocks are allowed."
        )

    if block["data"].get(field) == modified_value:
        raise ValueError(
            "The modified value must be different."
        )

    block["data"][field] = modified_value

    return copied_chain


def clear_simulation():
    st.session_state.tampered_blockchain = None
    st.session_state.tampering_details = None
    st.session_state.tampering_baseline = None
    st.session_state.original_protected = None


# =========================================
# 7. SESSION STATE
# =========================================

if "records" not in st.session_state:
    st.session_state.records = []

if "blockchain" not in st.session_state:
    st.session_state.blockchain = [
        create_genesis_block()
    ]

defaults = {
    "tampered_blockchain": None,
    "tampering_details": None,
    "tampering_baseline": None,
    "original_protected": None,
    "export_history": [],
    "export_bundle": None,
    "export_signature": None,
    "test_results": [],
    "test_timestamp": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = deepcopy(value)


# =========================================
# 8. SEARCH, FILTER AND SORT
# =========================================

def search_records(records, keyword):
    keyword = keyword.strip().casefold()

    if not keyword:
        return list(records)

    return [
        record for record in records
        if any(
            keyword in str(
                record.get(field, "")
            ).casefold()
            for field in [
                "creator",
                "title",
                "registration_id",
                "sha256"
            ]
        )
    ]


def filter_records(records, category):
    if category == "All Categories":
        return list(records)

    return [
        record for record in records
        if record.get("category") == category
    ]


def sort_records(records, option):
    records = list(records)

    if option == "Newest First":
        return sorted(
            reversed(records),
            key=lambda r: r.get(
                "registration_time", ""
            ),
            reverse=True
        )

    if option == "Oldest First":
        return sorted(
            records,
            key=lambda r: r.get(
                "registration_time", ""
            )
        )

    field = (
        "title" if "Work Title" in option
        else "creator"
    )

    return sorted(
        records,
        key=lambda r: str(
            r.get(field, "")
        ).casefold(),
        reverse=option.endswith("Z-A")
    )


def reset_filters(prefix):
    st.session_state[prefix + "_search"] = ""
    st.session_state[prefix + "_category"] = "All Categories"
    st.session_state[prefix + "_sort"] = "Newest First"


def record_filter_controls(prefix):
    col1, col2, col3 = st.columns([2, 1, 1])

    keyword = col1.text_input(
        "Search",
        placeholder="Creator, title, UUID or SHA-256",
        key=prefix + "_search"
    )

    category = col2.selectbox(
        "Media Category",
        ["All Categories"] + CATEGORIES,
        key=prefix + "_category"
    )

    sorting = col3.selectbox(
        "Sort By",
        SORT_OPTIONS,
        key=prefix + "_sort"
    )

    st.button(
        "Reset Filters",
        key=prefix + "_reset",
        on_click=reset_filters,
        args=(prefix,)
    )

    records = search_records(
        st.session_state.records,
        keyword
    )

    records = filter_records(
        records, category
    )

    records = sort_records(
        records, sorting
    )

    return records, {
        "keyword": keyword,
        "category": category,
        "sorting": sorting
    }


# =========================================
# 9. DISPLAY UTILITIES
# CORRECTED STEP 17 FUNCTION
# =========================================

def display_registration_details(record):
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Creator:**")
        st.text(str(record.get("creator", "")))

        st.markdown("**Work Title:**")
        st.text(str(record.get("title", "")))

        st.markdown("**Category:**")
        st.text(str(record.get("category", "")))

        st.markdown("**Description:**")
        st.text(str(record.get("description", "")))

    with col2:
        st.markdown("**File Name:**")
        st.text(str(record.get("file_name", "")))

        st.markdown("**File Type:**")
        st.text(str(record.get("file_type", "")))

        st.markdown("**File Size:**")
        st.text(
            f'{record.get("file_size", 0) / 1024:.2f} KB'
        )

        st.markdown("**Registration Date:**")
        st.text(
            str(record.get("registration_time", ""))
        )

    st.caption("Registration UUID")

    st.code(
        record.get("registration_id", ""),
        language=None
    )

    st.caption("SHA-256 Digital Fingerprint")

    st.code(
        get_record_fingerprint(record),
        language=None
    )


def display_block_details(block):
    show_metrics([
        ("Block Index", block.get("index", 0)),
        ("Block Type", block.get("block_type", ""))
    ])

    st.caption(
        "Timestamp: " + str(block.get("timestamp", ""))
    )

    st.caption("Previous Hash")

    st.code(
        block.get("previous_hash", ""),
        language=None
    )

    st.caption("Current Hash")

    st.code(
        block.get("hash", ""),
        language=None
    )


def display_integrity_statistics(report):
    show_metrics([
        ("Total Blocks", report["total_blocks"]),
        ("Valid Blocks", report["valid_blocks"]),
        ("Invalid Blocks", report["invalid_blocks"]),
        (
            "Integrity Status",
            "VALID" if report["is_valid"] else "INVALID"
        )
    ])

    if report["is_valid"]:
        st.success(
            "Blockchain integrity validation passed."
        )

    else:
        st.error(
            "Blockchain integrity validation failed."
        )

    for error in report["chain_errors"]:
        st.error(error)


def display_validation_results(report):
    rows = []

    for result in report["results"]:
        row = {
            "Block": result["index"],
            "Type": result["block_type"],
            "Status": (
                "PASS" if result["is_valid"] else "FAIL"
            )
        }

        for name, value in result["checks"].items():
            row[name] = (
                "N/A" if value is None
                else "PASS" if value else "FAIL"
            )

        row["Errors"] = " | ".join(
            result["errors"]
        )

        rows.append(row)

    if rows:
        show_dataframe(pd.DataFrame(rows))

    for result in report["results"]:
        with st.expander(
            f'Block #{result["index"]} - Validation Details'
        ):
            st.caption("Stored Hash")
            st.code(
                result["stored_hash"],
                language=None
            )

            st.caption("Recalculated Hash")
            st.code(
                result["recalculated_hash"],
                language=None
            )

            st.caption("Stored Previous Hash")
            st.code(
                result["stored_previous_hash"],
                language=None
            )

            st.caption("Expected Previous Hash")
            st.code(
                result["expected_previous_hash"],
                language=None
            )

            for error in result["errors"]:
                st.error(error)


def display_blockchain_statistics(blockchain):
    show_metrics([
        ("Total Blocks", len(blockchain)),
        (
            "Genesis Blocks",
            sum(
                b.get("block_type") == "Genesis"
                for b in blockchain
            )
        ),
        (
            "Registration Blocks",
            sum(
                b.get("block_type") == "Registration"
                for b in blockchain
            )
        ),
        (
            "Latest Block",
            blockchain[-1]["index"] if blockchain else 0
        )
    ])


def build_block_table(blockchain):
    return pd.DataFrame([
        {
            "Index": block["index"],
            "Type": block["block_type"],
            "Work Title": block["data"].get(
                "title", "Genesis"
            ),
            "Registration UUID": block["data"].get(
                "registration_id", ""
            ),
            "Timestamp": block["timestamp"],
            "Previous Hash": block["previous_hash"],
            "Current Hash": block["hash"]
        }
        for block in blockchain
    ])


# =========================================
# 10. CERTIFICATE VALIDATION
# =========================================

def validate_certificate_record(
    record,
    chain_report=None,
    blockchain=None
):
    if blockchain is None:
        blockchain = st.session_state.blockchain

    if chain_report is None:
        chain_report = validate_blockchain(blockchain)

    if not chain_report["is_valid"]:
        return False, "Original blockchain is invalid.", None

    try:
        uuid.UUID(
            str(record.get("registration_id"))
        )

    except (ValueError, TypeError, AttributeError):
        return False, "Invalid registration UUID.", None

    block = find_registration_block(
        record.get("registration_id"),
        blockchain
    )

    if block is None:
        return False, "Registration block not found.", None

    if block["data"] != prepare_block_data(record):
        return False, "Registration metadata mismatch.", None

    if record.get("block_index") != block["index"]:
        return False, "Block index mismatch.", None

    if record.get("block_hash") != block["hash"]:
        return False, "Block hash mismatch.", None

    for field in [
        "creator",
        "title",
        "category",
        "registration_time",
        "sha256"
    ]:
        value = record.get(field)

        if not isinstance(value, str) or not value.strip():
            return False, "Required metadata missing.", None

    if not is_valid_sha256(record["sha256"]):
        return False, "Invalid fingerprint.", None

    if record.get("declaration") is not True:
        return False, "Copyright declaration missing.", None

    file_bytes = record.get("file_bytes")

    if not isinstance(file_bytes, bytes):
        return False, "Original file unavailable.", None

    if generate_fingerprint(file_bytes) != record["sha256"]:
        return False, "Original fingerprint mismatch.", None

    return True, "Certificate validation passed.", block


def count_available_certificates(chain_report=None):
    if chain_report is None:
        chain_report = validate_blockchain(
            st.session_state.blockchain
        )

    return sum(
        validate_certificate_record(
            record,
            chain_report
        )[0]
        for record in st.session_state.records
    )


# =========================================
# 11. QR CODE GENERATION
# =========================================

def certificate_metadata(record, block):
    return {
        "system": "Copyright Ledger",
        "certificate_id": generate_certificate_id(record),
        "registration_id": record["registration_id"],
        "sha256": record["sha256"],
        "block_index": block["index"],
        "block_hash": block["hash"]
    }


def generate_certificate_qr(record, block):
    qr_text = json.dumps(
        certificate_metadata(record, block),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    )

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4
    )

    qr.add_data(qr_text)
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    buffer = BytesIO()

    image.save(
        buffer,
        format="PNG"
    )

    return buffer.getvalue()


# =========================================
# 12. PDF UTILITIES
# =========================================

def pdf_style(
    name,
    size=10,
    bold=False,
    centered=False
):
    return ParagraphStyle(
        name,
        fontName=(
            "Helvetica-Bold" if bold
            else "Helvetica"
        ),
        fontSize=size,
        leading=size + 4,
        textColor=colors.HexColor("#14243B"),
        alignment=1 if centered else 0,
        splitLongWords=True
    )


def safe_paragraph(value, style):
    return Paragraph(
        escape(str(value)),
        style
    )


def draw_report_footer(canvas, document):
    canvas.saveState()

    width, height = document.pagesize

    canvas.setStrokeColor(
        colors.HexColor("#CBD5E1")
    )

    canvas.line(
        35, 35, width - 35, 35
    )

    canvas.setFont("Helvetica", 8)

    canvas.setFillColor(
        colors.HexColor("#475569")
    )

    canvas.drawString(
        35, 22,
        "Copyright Ledger | Academic Prototype"
    )

    canvas.drawRightString(
        width - 35,
        22,
        f"Page {document.page}"
    )

    canvas.restoreState()


def draw_certificate_border(canvas, document):
    canvas.saveState()

    width, height = document.pagesize

    canvas.setStrokeColor(
        colors.HexColor("#14243B")
    )

    canvas.setLineWidth(2)

    canvas.rect(
        18, 18,
        width - 36,
        height - 36
    )

    canvas.setStrokeColor(
        colors.HexColor("#B69A58")
    )

    canvas.setLineWidth(1)

    canvas.rect(
        25, 25,
        width - 50,
        height - 50
    )

    canvas.restoreState()

    draw_report_footer(canvas, document)


def styled_pdf_table(rows, widths):
    table = LongTable(
        rows,
        colWidths=widths,
        repeatRows=1
    )

    table.setStyle(TableStyle([
        (
            "BACKGROUND",
            (0, 0), (-1, 0),
            colors.HexColor("#14243B")
        ),
        (
            "VALIGN",
            (0, 0), (-1, -1),
            "TOP"
        ),
        (
            "GRID",
            (0, 0), (-1, -1),
            0.4,
            colors.HexColor("#CBD5E1")
        ),
        (
            "ROWBACKGROUNDS",
            (0, 1), (-1, -1),
            [
                colors.white,
                colors.HexColor("#F1F5F9")
            ]
        )
    ]))

    return table


def pdf_header_style():
    return ParagraphStyle(
        "WhiteHeader",
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=colors.white
    )


# =========================================
# 13. PDF CERTIFICATE GENERATION
# =========================================

def generate_certificate_pdf(record, block):
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=45,
        rightMargin=45,
        topMargin=38,
        bottomMargin=50,
        title="Copyright Registration Certificate",
        author="Copyright Ledger"
    )

    heading = pdf_style(
        "Heading", 18, True, True
    )

    title_style = pdf_style(
        "Title", 24, True, True
    )

    centered = pdf_style(
        "Centered", 10, False, True
    )

    name_style = pdf_style(
        "Name", 16, True, True
    )

    normal = pdf_style("Normal", 9)
    label = pdf_style("Label", 9, True)

    story = [
        Paragraph("COPYRIGHT LEDGER", heading),
        Paragraph(
            "DIGITAL MEDIA PROTECTION SYSTEM",
            centered
        ),
        Spacer(1, 8),
        Paragraph(
            "Certificate of Registration",
            title_style
        ),
        Spacer(1, 6),
        Paragraph(
            "This academic prototype records the work of",
            centered
        ),
        safe_paragraph(
            record["creator"],
            name_style
        ),
        Paragraph(
            "Registered Digital Work",
            centered
        ),
        safe_paragraph(
            record["title"],
            name_style
        ),
        Spacer(1, 8)
    ]

    fields = [
        (
            "Certificate ID",
            generate_certificate_id(record)
        ),
        ("Media Category", record["category"]),
        ("Registration Date", record["registration_time"]),
        ("Registration UUID", record["registration_id"]),
        ("SHA-256 Fingerprint", record["sha256"]),
        ("Blockchain Block Index", block["index"]),
        ("Previous Block Hash", block["previous_hash"]),
        ("Current Block Hash", block["hash"])
    ]

    rows = [
        [
            safe_paragraph(key, label),
            safe_paragraph(value, normal)
        ]
        for key, value in fields
    ]

    table = Table(
        rows,
        colWidths=[
            145,
            document.width - 145
        ]
    )

    table.setStyle(TableStyle([
        (
            "BACKGROUND",
            (0, 0), (0, -1),
            colors.HexColor("#F1F5F9")
        ),
        (
            "VALIGN",
            (0, 0), (-1, -1),
            "TOP"
        ),
        (
            "TOPPADDING",
            (0, 0), (-1, -1),
            3
        ),
        (
            "BOTTOMPADDING",
            (0, 0), (-1, -1),
            3
        )
    ]))

    story.append(table)
    story.append(Spacer(1, 8))

    qr_image = Image(
        BytesIO(
            generate_certificate_qr(record, block)
        ),
        width=90,
        height=90
    )

    qr_table = Table(
        [[
            qr_image,
            Paragraph(
                "Blockchain Integrity: VALID at generation."
                "<br/>Scan the QR Code to read metadata."
                "<br/>Independent verification requires "
                "the corresponding registration record.",
                normal
            )
        ]],
        colWidths=[
            110,
            document.width - 110
        ]
    )

    qr_table.setStyle(TableStyle([
        (
            "VALIGN",
            (0, 0), (-1, -1),
            "MIDDLE"
        )
    ]))

    story.append(qr_table)

    story.append(Paragraph(
        "Academic prototype only. This certificate does not "
        "establish official legal copyright ownership.",
        centered
    ))

    document.build(
        story,
        onFirstPage=draw_certificate_border,
        onLaterPages=draw_certificate_border
    )

    return buffer.getvalue()


# =========================================
# 14. EXPORT DATA PREPARATION
# =========================================

EXPORT_COLUMNS = [
    "Registration UUID",
    "Certificate ID",
    "Creator Name",
    "Work Title",
    "Media Category",
    "Description",
    "File Name",
    "File Type",
    "File Size (Bytes)",
    "Registration Date",
    "SHA-256 Fingerprint",
    "Block Index",
    "Block Hash",
    "Copyright Declaration"
]


def prepare_export_records(records):
    return [
        {
            "Registration UUID": r.get("registration_id", ""),
            "Certificate ID": generate_certificate_id(r),
            "Creator Name": r.get("creator", ""),
            "Work Title": r.get("title", ""),
            "Media Category": r.get("category", ""),
            "Description": r.get("description", ""),
            "File Name": r.get("file_name", ""),
            "File Type": r.get("file_type", ""),
            "File Size (Bytes)": r.get("file_size", 0),
            "Registration Date": r.get("registration_time", ""),
            "SHA-256 Fingerprint": get_record_fingerprint(r),
            "Block Index": r.get("block_index"),
            "Block Hash": r.get("block_hash", ""),
            "Copyright Declaration": r.get("declaration", False)
        }
        for r in records
    ]


def build_export_dataframe(records):
    return pd.DataFrame(
        prepare_export_records(records),
        columns=EXPORT_COLUMNS
    )


def sanitize_spreadsheet_value(value):
    if isinstance(value, str):
        if value.lstrip().startswith(
            ("=", "+", "-", "@")
        ):
            return "'" + value

        if value.startswith(
            ("\t", "\r", "\n")
        ):
            return "'" + value

    return value


def sanitize_dataframe(dataframe):
    return dataframe.map(
        sanitize_spreadsheet_value
    )


# =========================================
# 15. CSV AND EXCEL EXPORT
# =========================================

def generate_csv_export(records):
    dataframe = sanitize_dataframe(
        build_export_dataframe(records)
    )

    return dataframe.to_csv(
        index=False
    ).encode("utf-8-sig")


def generate_excel_export(records):
    buffer = BytesIO()

    dataframe = sanitize_dataframe(
        build_export_dataframe(records)
    )

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl"
    ) as writer:

        dataframe.to_excel(
            writer,
            sheet_name="Registrations",
            index=False
        )

        summary = pd.DataFrame({
            "Metric": [
                "Total Registrations",
                "Export Date",
                "System Version"
            ],
            "Value": [
                len(records),
                current_timestamp(),
                VERSION
            ]
        })

        summary.to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )

        distribution = (
            dataframe["Media Category"]
            .value_counts()
            .rename_axis("Media Category")
            .reset_index(name="Registrations")
        )

        distribution.to_excel(
            writer,
            sheet_name="Media Distribution",
            index=False
        )

        for sheet in writer.book.worksheets:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions

            for cell in sheet[1]:
                cell.font = Font(
                    bold=True,
                    color="FFFFFF"
                )

                cell.fill = PatternFill(
                    "solid",
                    fgColor="14243B"
                )

            for column in sheet.columns:
                letter = column[0].column_letter

                length = max(
                    len(str(cell.value or ""))
                    for cell in column
                )

                sheet.column_dimensions[letter].width = min(
                    max(length + 3, 14),
                    55
                )

    return buffer.getvalue()


# =========================================
# 16. JSON EXPORT
# =========================================

def generate_registration_json(
    records,
    filters=None
):
    payload = {
        "system": "Copyright Ledger",
        "version": VERSION,
        "exported_at": current_timestamp(),
        "total_records": len(records),
        "filters": filters or {},
        "registrations": prepare_export_records(records)
    }

    return json.dumps(
        payload,
        ensure_ascii=False,
        indent=4
    ).encode("utf-8")


def generate_blockchain_json(blockchain):
    report = validate_blockchain(blockchain)

    if not report["is_valid"]:
        raise ValueError(
            "Invalid blockchain cannot be exported."
        )

    payload = {
        "system": "Copyright Ledger",
        "version": VERSION,
        "exported_at": current_timestamp(),
        "integrity": "VALID",
        "total_blocks": len(blockchain),
        "blockchain": deepcopy(blockchain)
    }

    return json.dumps(
        payload,
        ensure_ascii=False,
        indent=4
    ).encode("utf-8")


# =========================================
# 17. PDF REGISTRATION REPORT
# =========================================

def generate_registration_report(
    records,
    blockchain,
    filters=None
):
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=35,
        rightMargin=35,
        topMargin=35,
        bottomMargin=48,
        title="Copyright Registration Report"
    )

    heading = pdf_style(
        "ReportHeading", 20, True, True
    )

    normal = pdf_style("ReportNormal", 9)
    label = pdf_style("ReportLabel", 10, True)
    header = pdf_header_style()

    report = validate_blockchain(blockchain)

    story = [
        Paragraph("COPYRIGHT LEDGER", heading),
        Paragraph(
            "Registration and Analytics Report",
            heading
        ),
        Spacer(1, 12),
        safe_paragraph(
            "Generated: " + current_timestamp(),
            normal
        ),
        safe_paragraph(
            f"Selected Registrations: {len(records)}",
            normal
        ),
        safe_paragraph(
            f'Original Blockchain Blocks: {report["total_blocks"]}',
            normal
        ),
        safe_paragraph(
            "Blockchain Integrity: "
            + (
                "VALID" if report["is_valid"]
                else "INVALID"
            ),
            normal
        ),
        Spacer(1, 10)
    ]

    if filters:
        story.append(
            Paragraph("Applied Filters", label)
        )

        for key, value in filters.items():
            story.append(
                safe_paragraph(
                    f"{key}: {value}",
                    normal
                )
            )

    story.append(Spacer(1, 10))

    story.append(
        Paragraph("Media Distribution", label)
    )

    distribution = pd.Series(
        [
            r.get("category", "Other")
            for r in records
        ],
        dtype="object"
    ).value_counts()

    for category, count in distribution.items():
        story.append(
            safe_paragraph(
                f"{category}: {count}",
                normal
            )
        )

    story.append(Spacer(1, 12))

    rows = [[
        Paragraph("No.", header),
        Paragraph("Creator", header),
        Paragraph("Work Title", header),
        Paragraph("Category", header),
        Paragraph("Registration Date", header)
    ]]

    for index, record in enumerate(records, 1):
        rows.append([
            safe_paragraph(index, normal),
            safe_paragraph(record["creator"], normal),
            safe_paragraph(record["title"], normal),
            safe_paragraph(record["category"], normal),
            safe_paragraph(record["registration_time"], normal)
        ])

    story.append(
        styled_pdf_table(
            rows,
            [
                30, 110, 140, 95,
                document.width - 375
            ]
        )
    )

    story.append(Spacer(1, 12))

    for record in records:
        story.append(
            safe_paragraph(
                record["title"],
                label
            )
        )

        metadata = prepare_export_records(
            [record]
        )[0]

        for field, value in metadata.items():
            story.append(
                safe_paragraph(
                    f"{field}: {value}",
                    normal
                )
            )

        story.append(Spacer(1, 10))

    story.append(Paragraph(
        "Academic prototype only. This report is not "
        "proof of legal copyright ownership.",
        normal
    ))

    document.build(
        story,
        onFirstPage=draw_report_footer,
        onLaterPages=draw_report_footer
    )

    return buffer.getvalue()


# =========================================
# 18. EXPORT ENGINE AND STATISTICS
# =========================================

def record_export_activity(
    format_name,
    record_count,
    scope
):
    st.session_state.export_history.append({
        "Format": format_name,
        "Records": record_count,
        "Scope": scope,
        "Timestamp": current_timestamp()
    })


def export_signature(
    records,
    blockchain,
    filters
):
    payload = {
        "records": prepare_export_records(records),
        "blockchain": blockchain,
        "filters": filters
    }

    return generate_fingerprint(
        json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False
        ).encode("utf-8")
    )


def generate_export_bundle(
    records,
    blockchain,
    filters=None
):
    isolated_records = deepcopy(records)
    isolated_chain = deepcopy(blockchain)

    if not validate_blockchain(
        isolated_chain
    )["is_valid"]:
        raise ValueError(
            "Original blockchain integrity is invalid."
        )

    return {
        "CSV": generate_csv_export(
            isolated_records
        ),
        "Excel": generate_excel_export(
            isolated_records
        ),
        "Registration JSON": generate_registration_json(
            isolated_records,
            filters
        ),
        "Blockchain JSON": generate_blockchain_json(
            isolated_chain
        ),
        "PDF Report": generate_registration_report(
            isolated_records,
            isolated_chain,
            filters
        )
    }


def prepare_export_bundle(records, filters):
    records_before = deepcopy(
        st.session_state.records
    )

    chain_before = deepcopy(
        st.session_state.blockchain
    )

    bundle = generate_export_bundle(
        records,
        chain_before,
        filters
    )

    if (
        records_before != st.session_state.records
        or chain_before != st.session_state.blockchain
    ):
        raise RuntimeError(
            "Original data protection check failed."
        )

    return bundle


# =========================================
# 19. ISOLATED TEST DATA - STEP 18
# =========================================

def diagnostic_fixture():
    records = []

    blockchain = [
        create_genesis_block()
    ]

    samples = [
        (
            "Test Creator A",
            "Test Article",
            "Written Content",
            b"abc"
        ),
        (
            "Test Creator B",
            "Test Photography",
            "Photography",
            b"Independent photography test"
        ),
        (
            "Test Creator C",
            "Test Music",
            "Music",
            b"Independent music test"
        )
    ]

    for index, sample in enumerate(samples, 1):
        creator, title, category, content = sample

        record = {
            "registration_id": str(uuid.uuid4()),
            "sha256": generate_fingerprint(content),
            "creator": creator,
            "title": title,
            "category": category,
            "description": "Synthetic diagnostic data",
            "file_name": f"test_{index}.txt",
            "file_type": "text/plain",
            "file_size": len(content),
            "file_bytes": content,
            "declaration": True,
            "registration_time": current_timestamp()
        }

        block = create_registration_block(
            record,
            blockchain
        )

        record["block_index"] = block["index"]
        record["block_hash"] = block["hash"]

        records.append(record)
        blockchain.append(block)

    return records, blockchain


# =========================================
# 20. TEST ASSERTION UTILITIES
# =========================================

def require(condition, message):
    if not condition:
        raise AssertionError(message)


def expect_exception(function, expected_type):
    try:
        function()

    except expected_type:
        return True

    return False


def is_pdf_bytes(data):
    return (
        isinstance(data, bytes)
        and data.startswith(b"%PDF-")
        and data.rstrip().endswith(b"%%EOF")
    )


def is_png_bytes(data):
    if not isinstance(data, bytes):
        return False

    if not data.startswith(
        b"\x89PNG\r\n\x1a\n"
    ):
        return False

    try:
        with PILImage.open(
            BytesIO(data)
        ) as image:

            if image.format != "PNG":
                return False

            if image.width <= 0 or image.height <= 0:
                return False

            image.verify()

        return True

    except Exception:
        return False


# =========================================
# 21. TESTING REPORT GENERATOR
# =========================================

def generate_testing_report(
    results,
    tested_at
):
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=35,
        rightMargin=35,
        topMargin=35,
        bottomMargin=48,
        title="System Testing and Validation Report"
    )

    heading = pdf_style(
        "TestHeading", 19, True, True
    )

    normal = pdf_style(
        "TestNormal", 9
    )

    header = pdf_header_style()

    total = len(results)

    passed = sum(
        result["Status"] == "PASS"
        for result in results
    )

    failed = total - passed

    rate = (
        passed / total * 100
        if total else 0
    )

    story = [
        Paragraph("COPYRIGHT LEDGER", heading),
        Paragraph(
            "System Testing and Validation Report",
            heading
        ),
        Spacer(1, 12),
        safe_paragraph(
            f"System Version: {VERSION}",
            normal
        ),
        safe_paragraph(
            f"Test Date: {tested_at}",
            normal
        ),
        safe_paragraph(
            f"Python Version: {sys.version.split()[0]}",
            normal
        ),
        safe_paragraph(
            f"Total Tests: {total}",
            normal
        ),
        safe_paragraph(
            f"Passed: {passed}",
            normal
        ),
        safe_paragraph(
            f"Failed: {failed}",
            normal
        ),
        safe_paragraph(
            f"Success Rate: {rate:.2f}%",
            normal
        ),
        Spacer(1, 12)
    ]

    rows = [[
        Paragraph("ID", header),
        Paragraph("Test Name", header),
        Paragraph("Status", header),
        Paragraph("Diagnostic", header)
    ]]

    for result in results:
        rows.append([
            safe_paragraph(
                result["ID"], normal
            ),
            safe_paragraph(
                result["Test"], normal
            ),
            safe_paragraph(
                result["Status"], normal
            ),
            safe_paragraph(
                result["Diagnostic"], normal
            )
        ])

    story.append(
        styled_pdf_table(
            rows,
            [
                38, 155, 52,
                document.width - 245
            ]
        )
    )

    story.append(Spacer(1, 12))

    if total == 30 and failed == 0:
        assessment = (
            "Internal functional tests passed. "
            "Manual interface and deployment validation "
            "remain necessary."
        )

    else:
        assessment = (
            "Functional validation is incomplete "
            "or contains failed tests."
        )

    story.append(
        safe_paragraph(
            "Readiness Assessment: " + assessment,
            normal
        )
    )

    story.append(Spacer(1, 8))

    story.append(Paragraph(
        "Testing uses synthetic data. PDF checks validate "
        "basic file structure. QR Code checks do not replace "
        "manual decoding. Passing these tests does not "
        "establish complete security or production readiness.",
        normal
    ))

    document.build(
        story,
        onFirstPage=draw_report_footer,
        onLaterPages=draw_report_footer
    )

    return buffer.getvalue()


# =========================================
# 22. AUTOMATED FUNCTIONAL TESTS
# =========================================

def run_diagnostics(
    original_records,
    original_chain
):
    results = []

    records_before = deepcopy(original_records)
    chain_before = deepcopy(original_chain)

    def execute(test_id, name, test_function):
        started = time.perf_counter()

        try:
            test_function()

            status = "PASS"
            diagnostic = "Acceptance condition satisfied."

        except Exception as error:
            status = "FAIL"

            diagnostic = (
                type(error).__name__
                + ": "
                + str(error)
            )

        duration = (
            time.perf_counter() - started
        ) * 1000

        results.append({
            "ID": test_id,
            "Test": name,
            "Status": status,
            "Duration (ms)": round(duration, 3),
            "Diagnostic": diagnostic
        })

    # TEST 01
    def test_sha256_reference():
        expected = (
            "ba7816bf8f01cfea414140de5dae2223"
            "b00361a396177a9cb410ff61f20015ad"
        )

        require(
            generate_fingerprint(b"abc") == expected,
            "SHA-256 reference mismatch."
        )

    # TEST 02
    def test_identical_hash():
        require(
            generate_fingerprint(b"same file")
            == generate_fingerprint(b"same file"),
            "Identical file hashes differ."
        )

    # TEST 03
    def test_modified_hash():
        require(
            generate_fingerprint(b"abc")
            != generate_fingerprint(b"abd"),
            "Modified file was not distinguished."
        )

    # TEST 04
    def test_duplicate_detection():
        records, chain = diagnostic_fixture()

        duplicate = find_duplicate(
            records,
            generate_fingerprint(b"abc")
        )

        require(
            duplicate is not None
            and duplicate["registration_id"]
            == records[0]["registration_id"],
            "Duplicate detection failed."
        )

    # TEST 05
    def test_unique_detection():
        records, chain = diagnostic_fixture()

        require(
            find_duplicate(
                records,
                generate_fingerprint(
                    b"Unregistered test file"
                )
            ) is None,
            "Unique file incorrectly detected as duplicate."
        )

    # TEST 06
    def test_registration_uuid():
        records, chain = diagnostic_fixture()

        identifiers = [
            r["registration_id"]
            for r in records
        ]

        require(
            all(
                uuid.UUID(value).version == 4
                for value in identifiers
            )
            and len(set(identifiers)) == len(records),
            "Registration UUID validation failed."
        )

    # TEST 07
    def test_genesis():
        genesis = create_genesis_block()

        require(
            genesis["index"] == 0
            and genesis["previous_hash"] == "0" * 64
            and validate_blockchain(
                [genesis]
            )["is_valid"],
            "Genesis validation failed."
        )

    # TEST 08
    def test_registration_block():
        records, chain = diagnostic_fixture()

        require(
            len(chain) == len(records) + 1
            and chain[1]["block_type"] == "Registration"
            and chain[1]["data"]
            == prepare_block_data(records[0]),
            "Registration block creation failed."
        )

    # TEST 09
    def test_valid_blockchain():
        records, chain = diagnostic_fixture()

        report = validate_blockchain(chain)

        require(
            report["is_valid"]
            and report["valid_blocks"] == 4
            and report["invalid_blocks"] == 0,
            "Valid blockchain rejected."
        )

    # TEST 10
    def test_previous_hash():
        records, chain = diagnostic_fixture()

        chain[1]["previous_hash"] = "f" * 64

        chain[1]["hash"] = calculate_block_hash(
            chain[1]
        )

        report = validate_blockchain(chain)

        require(
            not report["is_valid"]
            and report["results"][1]["checks"][
                "Previous Hash"
            ] is False,
            "Invalid previous hash accepted."
        )

    # TEST 11
    def test_current_hash():
        records, chain = diagnostic_fixture()

        chain[1]["hash"] = "0" * 64

        report = validate_blockchain(chain)

        require(
            not report["is_valid"]
            and report["results"][1]["checks"][
                "Current Hash"
            ] is False,
            "Invalid current hash accepted."
        )

    # TEST 12
    def test_safe_tampering():
        records, chain = diagnostic_fixture()

        baseline = deepcopy(chain)

        simulated = simulate_tampering(
            chain,
            1,
            "title",
            "Modified Test Title"
        )

        require(
            not validate_blockchain(
                simulated
            )["is_valid"]
            and validate_blockchain(
                chain
            )["is_valid"]
            and chain == baseline
            and simulated[1]["data"]["title"]
            == "Modified Test Title",
            "Tampering detection or isolation failed."
        )

    # TEST 13
    def test_invalid_tampering():
        records, chain = diagnostic_fixture()

        require(
            expect_exception(
                lambda: simulate_tampering(
                    chain,
                    0,
                    "title",
                    "Invalid modification"
                ),
                ValueError
            )
            and expect_exception(
                lambda: simulate_tampering(
                    chain,
                    1,
                    "title",
                    chain[1]["data"]["title"]
                ),
                ValueError
            ),
            "Invalid tampering request was accepted."
        )

    # TEST 14
    def test_certificate_id():
        records, chain = diagnostic_fixture()

        expected = (
            "CERT-"
            + records[0]["registration_id"].upper()
        )

        require(
            generate_certificate_id(records[0])
            == expected,
            "Certificate ID mismatch."
        )

    # TEST 15
    def test_certificate_validation():
        records, chain = diagnostic_fixture()

        record = records[0]

        valid, message, block = validate_certificate_record(
            record,
            blockchain=chain
        )

        require(
            valid
            and block["index"] == 1,
            message
        )

        modified = deepcopy(record)
        modified["file_bytes"] = b"modified"

        require(
            not validate_certificate_record(
                modified,
                blockchain=chain
            )[0],
            "Modified original file was accepted."
        )

    # TEST 16
    def test_pdf_certificate():
        records, chain = diagnostic_fixture()

        pdf = generate_certificate_pdf(
            records[0],
            chain[1]
        )

        require(
            is_pdf_bytes(pdf),
            "Certificate PDF signature invalid."
        )

    # TEST 17
    def test_qr_png():
        records, chain = diagnostic_fixture()

        image = generate_certificate_qr(
            records[0],
            chain[1]
        )

        require(
            is_png_bytes(image),
            "QR Code PNG validation failed."
        )

    # TEST 18
    def test_qr_metadata():
        records, chain = diagnostic_fixture()

        metadata = certificate_metadata(
            records[0],
            chain[1]
        )

        require(
            metadata["registration_id"]
            == records[0]["registration_id"]
            and metadata["sha256"]
            == records[0]["sha256"]
            and metadata["block_hash"]
            == chain[1]["hash"]
            and metadata["block_index"] == 1
            and metadata["certificate_id"]
            == generate_certificate_id(records[0]),
            "QR payload metadata mismatch."
        )

    # TEST 19
    def test_csv_export():
        records, chain = diagnostic_fixture()

        data = generate_csv_export(records)

        dataframe = pd.read_csv(
            BytesIO(data),
            dtype=str,
            keep_default_na=False
        )

        require(
            len(dataframe) == len(records)
            and dataframe["Registration UUID"].tolist()
            == [
                r["registration_id"]
                for r in records
            ]
            and dataframe["SHA-256 Fingerprint"].tolist()
            == [
                r["sha256"]
                for r in records
            ],
            "CSV round-trip validation failed."
        )

    # TEST 20
    def test_excel_export():
        records, chain = diagnostic_fixture()

        data = generate_excel_export(records)

        workbook = load_workbook(
            BytesIO(data),
            read_only=True
        )

        try:
            require(
                set(workbook.sheetnames) == {
                    "Registrations",
                    "Summary",
                    "Media Distribution"
                },
                "Required Excel sheets missing."
            )

            sheet = workbook["Registrations"]

            rows = list(
                sheet.values
            )

            require(
                len(rows) == len(records) + 1
                and rows[1][0]
                == records[0]["registration_id"],
                "Excel round-trip validation failed."
            )

        finally:
            workbook.close()

    # TEST 21
    def test_registration_json():
        records, chain = diagnostic_fixture()

        payload = json.loads(
            generate_registration_json(records)
        )

        require(
            payload["total_records"] == len(records)
            and payload["registrations"]
            == prepare_export_records(records),
            "Registration JSON round-trip failed."
        )

    # TEST 22
    def test_blockchain_json():
        records, chain = diagnostic_fixture()

        payload = json.loads(
            generate_blockchain_json(chain)
        )

        require(
            payload["blockchain"] == chain
            and payload["total_blocks"] == len(chain)
            and validate_blockchain(
                payload["blockchain"]
            )["is_valid"],
            "Blockchain JSON round-trip failed."
        )

    # TEST 23
    def test_pdf_report():
        records, chain = diagnostic_fixture()

        report = generate_registration_report(
            records,
            chain
        )

        require(
            is_pdf_bytes(report),
            "Registration report PDF invalid."
        )

    # TEST 24
    def test_filtered_export():
        records, chain = diagnostic_fixture()

        selected = filter_records(
            records,
            "Photography"
        )

        selected = search_records(
            selected,
            "Test Creator B"
        )

        payload = json.loads(
            generate_registration_json(
                selected,
                {"category": "Photography"}
            )
        )

        require(
            payload["total_records"] == 1
            and payload["registrations"][0][
                "Media Category"
            ] == "Photography",
            "Filtered export contains incorrect records."
        )

    # TEST 25
    def test_spreadsheet_protection():
        records, chain = diagnostic_fixture()

        records[0]["title"] = "=1+1"

        data = generate_excel_export(records)

        workbook = load_workbook(
            BytesIO(data)
        )

        try:
            cell = workbook["Registrations"]["D2"]

            require(
                cell.data_type != "f"
                and cell.value == "'=1+1",
                "Spreadsheet formula protection failed."
            )

        finally:
            workbook.close()

    # TEST 26
    def test_malformed_blockchain():
        require(
            not validate_blockchain([])["is_valid"]
            and not validate_blockchain(None)["is_valid"]
            and not validate_blockchain(
                [None]
            )["is_valid"],
            "Malformed blockchain was accepted."
        )

    # TEST 27
    def test_invalid_blockchain_export():
        records, chain = diagnostic_fixture()

        modified = simulate_tampering(
            chain,
            1,
            "title",
            "Invalid Export"
        )

        require(
            expect_exception(
                lambda: generate_blockchain_json(
                    modified
                ),
                ValueError
            ),
            "Invalid blockchain export was permitted."
        )

    # TEST 28
    def test_testing_report():
        sample = [{
            "ID": "SAMPLE",
            "Test": "Report fixture",
            "Status": "PASS",
            "Duration (ms)": 0,
            "Diagnostic": "Synthetic report test."
        }]

        report = generate_testing_report(
            sample,
            current_timestamp()
        )

        require(
            is_pdf_bytes(report),
            "Testing report generation failed."
        )

    # TEST 29
    def test_original_records():
        records, chain = diagnostic_fixture()

        baseline = deepcopy(records)

        generate_export_bundle(
            records,
            chain
        )

        generate_certificate_pdf(
            records[0],
            chain[1]
        )

        require(
            records == baseline
            and original_records == records_before,
            "Original registration data changed."
        )

    # TEST 30
    def test_original_blockchain():
        records, chain = diagnostic_fixture()

        baseline = deepcopy(chain)

        simulate_tampering(
            chain,
            1,
            "title",
            "Protection Test"
        )

        generate_export_bundle(
            records,
            chain
        )

        require(
            chain == baseline
            and original_chain == chain_before,
            "Original blockchain changed."
        )

    test_cases = [
        ("T01", "SHA-256 Reference Vector", test_sha256_reference),
        ("T02", "Identical File Hash", test_identical_hash),
        ("T03", "Modified File Hash", test_modified_hash),
        ("T04", "Duplicate Detection", test_duplicate_detection),
        ("T05", "Unique File Detection", test_unique_detection),
        ("T06", "Registration UUID", test_registration_uuid),
        ("T07", "Genesis Block Validation", test_genesis),
        ("T08", "Registration Block Creation", test_registration_block),
        ("T09", "Valid Blockchain Integrity", test_valid_blockchain),
        ("T10", "Previous Hash Rejection", test_previous_hash),
        ("T11", "Current Hash Rejection", test_current_hash),
        ("T12", "Safe Tampering and Isolation", test_safe_tampering),
        ("T13", "Invalid Tampering Rejection", test_invalid_tampering),
        ("T14", "Certificate ID Generation", test_certificate_id),
        ("T15", "Certificate Record Validation", test_certificate_validation),
        ("T16", "PDF Certificate Signature", test_pdf_certificate),
        ("T17", "QR Code PNG Validation", test_qr_png),
        ("T18", "QR Metadata Validation", test_qr_metadata),
        ("T19", "CSV Round-Trip Validation", test_csv_export),
        ("T20", "Excel Round-Trip Validation", test_excel_export),
        ("T21", "Registration JSON Validation", test_registration_json),
        ("T22", "Blockchain JSON Validation", test_blockchain_json),
        ("T23", "PDF Registration Report", test_pdf_report),
        ("T24", "Filtered Data Export", test_filtered_export),
        ("T25", "Spreadsheet Formula Protection", test_spreadsheet_protection),
        ("T26", "Malformed Blockchain Rejection", test_malformed_blockchain),
        ("T27", "Invalid Blockchain Export Rejection", test_invalid_blockchain_export),
        ("T28", "Testing Report Generation", test_testing_report),
        ("T29", "Original Registration Protection", test_original_records),
        ("T30", "Original Blockchain Protection", test_original_blockchain)
    ]

    for test_id, name, function in test_cases:
        execute(
            test_id,
            name,
            function
        )

    return results


# =========================================
# 23. ENVIRONMENT DIAGNOSTICS
# =========================================

def environment_diagnostics():
    required = {
        "streamlit": "1.51.0",
        "numpy": "2.2.6",
        "pandas": "2.2.3",
        "reportlab": None,
        "qrcode": None,
        "openpyxl": None,
        "pillow": None
    }

    python_version = sys.version.split()[0]

    rows = [{
        "Component": "Python",
        "Required": "3.13.x",
        "Installed": python_version,
        "Status": (
            "PASS"
            if sys.version_info[:2] == (3, 13)
            else "FAIL"
        )
    }]

    for package, expected in required.items():
        try:
            installed = version(package)

            status = (
                "PASS"
                if expected is None
                or installed == expected
                else "FAIL"
            )

        except Exception:
            installed = "Not installed"
            status = "FAIL"

        rows.append({
            "Component": package,
            "Required": expected or "Installed",
            "Installed": installed,
            "Status": status
        })

    return rows


# =========================================
# 24. SYSTEM TESTING PAGE - STEP 18
# =========================================

def diagnostics_page():
    st.header(
        "System Testing and Diagnostics"
    )

    st.caption(
        "Automated functional testing, "
        "environment validation and readiness assessment."
    )

    st.info(
        "All functional tests use isolated synthetic data. "
        "Original registration records and blockchain "
        "are not intentionally modified."
    )

    st.subheader(
        "Environment Diagnostics"
    )

    environment = environment_diagnostics()

    show_dataframe(
        pd.DataFrame(environment)
    )

    environment_ok = all(
        row["Status"] == "PASS"
        for row in environment
    )

    if environment_ok:
        st.success(
            "Required environment checks passed."
        )

    else:
        st.warning(
            "One or more environment checks failed."
        )

    st.divider()

    st.subheader(
        "Automated Functional Testing"
    )

    show_metrics([
        (
            "Original Registrations",
            len(st.session_state.records)
        ),
        (
            "Original Blocks",
            len(st.session_state.blockchain)
        ),
        ("Available Tests", 30)
    ])

    col1, col2 = st.columns(2)

    run_tests = col1.button(
        "Run All Automated Tests",
        type="primary",
        width="stretch"
    )

    reset_tests = col2.button(
        "Clear Test Results",
        width="stretch"
    )

    if reset_tests:
        st.session_state.test_results = []
        st.session_state.test_timestamp = None

    if run_tests:
        try:
            st.session_state.test_results = []
            st.session_state.test_timestamp = None

            with st.spinner(
                "Running 30 isolated functional tests..."
            ):
                results = run_diagnostics(
                    st.session_state.records,
                    st.session_state.blockchain
                )

            st.session_state.test_results = results

            st.session_state.test_timestamp = (
                current_timestamp()
            )

        except Exception as error:
            st.error(
                f"Testing engine failed: {error}"
            )

    results = st.session_state.test_results

    if not results:
        st.info(
            "Click Run All Automated Tests to begin."
        )

        return

    total = len(results)

    passed = sum(
        result["Status"] == "PASS"
        for result in results
    )

    failed = total - passed

    rate = passed / total if total else 0

    duration = sum(
        result["Duration (ms)"]
        for result in results
    )

    st.divider()

    st.subheader("Test Result Statistics")

    show_metrics([
        ("Total Tests", total),
        ("Passed Tests", passed),
        ("Failed Tests", failed),
        ("Success Rate", f"{rate:.1%}")
    ])

    st.progress(float(rate))

    st.caption(
        f"Test time: {duration:.2f} ms | "
        f'Executed: {st.session_state.test_timestamp}'
    )

    if total == 30 and failed == 0:
        st.success(
            "All 30 automated functional tests passed."
        )

    else:
        st.error(
            f"{failed} test(s) failed. "
            "Review the diagnostic messages."
        )

    chart_data = pd.DataFrame({
        "Status": ["PASS", "FAIL"],
        "Tests": [passed, failed]
    })

    st.bar_chart(
        chart_data,
        x="Status",
        y="Tests"
    )

    st.subheader(
        "Detailed Test Results"
    )

    selected_status = st.radio(
        "Filter Test Results",
        ["All Results", "PASS", "FAIL"],
        horizontal=True
    )

    filtered = [
        result for result in results
        if selected_status == "All Results"
        or result["Status"] == selected_status
    ]

    if filtered:
        show_dataframe(
            pd.DataFrame(filtered)
        )

    else:
        st.info(
            "No results match the selected filter."
        )

    for result in filtered:
        with st.expander(
            f'{result["ID"]} | '
            f'{result["Test"]} | '
            f'{result["Status"]}'
        ):
            if result["Status"] == "PASS":
                st.success(
                    result["Diagnostic"]
                )

            else:
                st.error(
                    result["Diagnostic"]
                )

            st.caption(
                f'Duration: {result["Duration (ms)"]} ms'
            )

    st.divider()

    st.subheader(
        "Original Data Protection"
    )

    protection = [
        result for result in results
        if result["ID"] in ["T29", "T30"]
    ]

    for result in protection:
        if result["Status"] == "PASS":
            st.success(
                result["Test"] + ": PASS"
            )

        else:
            st.error(
                result["Test"] + ": FAIL"
            )

    original_report = validate_blockchain(
        st.session_state.blockchain
    )

    display_integrity_statistics(
        original_report
    )

    current_records_valid = (
        original_report["is_valid"]
        and len(st.session_state.blockchain)
        == len(st.session_state.records) + 1
        and all(
            validate_certificate_record(
                record,
                original_report
            )[0]
            for record in st.session_state.records
        )
        and len({
            record.get("registration_id")
            for record in st.session_state.records
        }) == len(st.session_state.records)
        and len({
            record.get("sha256")
            for record in st.session_state.records
        }) == len(st.session_state.records)
    )

    if current_records_valid:
        st.success(
            "Current registration and blockchain "
            "consistency checks passed."
        )

    else:
        st.error(
            "Current registration and blockchain "
            "consistency checks failed."
        )

    st.divider()

    st.subheader(
        "Deployment Readiness Assessment"
    )

    if (
        total == 30
        and failed == 0
        and environment_ok
        and current_records_valid
    ):
        st.success(
            "INTERNAL VALIDATION PASSED"
        )

        st.info(
            "Ready for manual validation and GitHub preparation. "
            "Cloud deployment and browser testing remain pending."
        )

    else:
        st.error(
            "NOT READY - Resolve failed or incomplete checks."
        )

    st.caption(
        "Passing functional tests does not prove complete "
        "security, legal validity or production readiness."
    )

    st.divider()

    st.subheader(
        "Download Testing Report"
    )

    try:
        csv_data = sanitize_dataframe(
            pd.DataFrame(results)
        ).to_csv(
            index=False
        ).encode("utf-8-sig")

        pdf_data = generate_testing_report(
            results,
            st.session_state.test_timestamp
        )

        col1, col2 = st.columns(2)

        col1.download_button(
            "Download Testing Report CSV",
            data=csv_data,
            file_name=(
                "testing_report_"
                + export_timestamp()
                + ".csv"
            ),
            mime="text/csv",
            width="stretch"
        )

        col2.download_button(
            "Download Testing Report PDF",
            data=pdf_data,
            file_name=(
                "testing_report_"
                + export_timestamp()
                + ".pdf"
            ),
            mime="application/pdf",
            width="stretch"
        )

    except Exception as error:
        st.error(
            f"Testing report generation failed: {error}"
        )


# =========================================
# 25. MODERN PROFESSIONAL DASHBOARD
# =========================================

def dashboard():
    records = st.session_state.records
    blockchain = st.session_state.blockchain
    history = st.session_state.export_history

    report = validate_blockchain(blockchain)

    available = count_available_certificates(
        report
    )

    unique_hashes = len({
        get_record_fingerprint(record)
        for record in records
    })

    categories = len({
        record.get("category")
        for record in records
    })

    st.header("Overview Dashboard")

    st.caption(
        "Digital registration, blockchain integrity "
        "and system performance analytics."
    )

    if report["is_valid"]:
        st.success(
            "System integrity: Original blockchain is VALID."
        )

    else:
        st.error(
            "System integrity: Original blockchain is INVALID."
        )

    show_metrics([
        ("Registered Works", len(records)),
        ("Unique Fingerprints", unique_hashes),
        ("Blockchain Blocks", report["total_blocks"]),
        ("Available Certificates", available)
    ])

    show_metrics([
        ("Media Categories", categories),
        ("Valid Blocks", report["valid_blocks"]),
        ("Invalid Blocks", report["invalid_blocks"]),
        ("Export Actions", len(history))
    ])

    st.divider()

    st.subheader("Registration Analytics")

    left, right = st.columns(2)

    with left:
        with st.container(border=True):
            st.markdown("#### Media Distribution")

            if records:
                distribution = (
                    pd.Series([
                        r["category"]
                        for r in records
                    ])
                    .value_counts()
                    .reindex(
                        CATEGORIES,
                        fill_value=0
                    )
                    .rename_axis("Category")
                    .reset_index(
                        name="Registrations"
                    )
                )

                st.bar_chart(
                    distribution,
                    x="Category",
                    y="Registrations",
                    color="#2563EB"
                )

                for _, row in distribution.iterrows():
                    if row["Registrations"] > 0:
                        percentage = (
                            row["Registrations"]
                            / len(records)
                        )

                        st.write(
                            f'{row["Category"]}: '
                            f'{row["Registrations"]} '
                            f'({percentage:.1%})'
                        )

                        st.progress(
                            float(percentage)
                        )

            else:
                st.info(
                    "Register works to view media analytics."
                )

    with right:
        with st.container(border=True):
            st.markdown("#### Registration Trend")

            if records:
                dates = pd.to_datetime(
                    [
                        r["registration_time"]
                        for r in records
                    ],
                    utc=True,
                    errors="coerce"
                )

                dates = (
                    pd.Series(dates)
                    .dropna()
                    .dt.floor("D")
                )

                daily = (
                    dates.value_counts()
                    .sort_index()
                )

                if not daily.empty:
                    daily = daily.reindex(
                        pd.date_range(
                            daily.index.min(),
                            daily.index.max(),
                            freq="D"
                        ),
                        fill_value=0
                    )

                    trend = pd.DataFrame({
                        "Date": daily.index,
                        "Registrations": daily.values
                    })

                    st.line_chart(
                        trend,
                        x="Date",
                        y="Registrations",
                        color="#0D9488"
                    )

                    st.caption(
                        "Daily registrations in UTC."
                    )

                else:
                    st.info(
                        "No valid registration dates."
                    )

            else:
                st.info(
                    "Registration trend is not available."
                )

    st.divider()

    st.subheader("Blockchain Analytics")

    left, right = st.columns(2)

    with left:
        with st.container(border=True):
            st.markdown(
                "#### Blockchain Composition"
            )

            blocks = [
                b for b in blockchain
                if isinstance(b, dict)
            ]

            composition = pd.DataFrame({
                "Block Type": [
                    "Genesis",
                    "Registration"
                ],
                "Blocks": [
                    sum(
                        b.get("block_type") == "Genesis"
                        for b in blocks
                    ),
                    sum(
                        b.get("block_type") == "Registration"
                        for b in blocks
                    )
                ]
            })

            st.bar_chart(
                composition,
                x="Block Type",
                y="Blocks",
                color="#7C3AED"
            )

    with right:
        with st.container(border=True):
            st.markdown(
                "#### Integrity Performance"
            )

            total = report["total_blocks"]

            rate = (
                report["valid_blocks"] / total
                if total else 0
            )

            st.metric(
                "Block Validation Rate",
                f"{rate:.1%}"
            )

            st.progress(float(rate))

            st.bar_chart(
                pd.DataFrame({
                    "Status": ["Valid", "Invalid"],
                    "Blocks": [
                        report["valid_blocks"],
                        report["invalid_blocks"]
                    ]
                }),
                x="Status",
                y="Blocks"
            )

    if report["is_valid"]:
        with st.expander(
            "Latest Blockchain Block"
        ):
            display_block_details(
                blockchain[-1]
            )

    st.divider()

    st.subheader(
        "Certificate and Export Analytics"
    )

    left, right = st.columns(2)

    with left:
        with st.container(border=True):
            st.markdown(
                "#### Certificate Statistics"
            )

            show_metrics([
                ("Available", available),
                (
                    "Unavailable",
                    len(records) - available
                )
            ])

            rate = (
                available / len(records)
                if records else 0
            )

            st.progress(float(rate))

            st.caption(
                f"Certificate eligibility: {rate:.1%}"
            )

    with right:
        with st.container(border=True):
            st.markdown(
                "#### Export Statistics"
            )

            st.metric(
                "Total Export Actions",
                len(history)
            )

            if history:
                export_data = (
                    pd.DataFrame(history)["Format"]
                    .value_counts()
                    .rename_axis("Format")
                    .reset_index(name="Actions")
                )

                st.bar_chart(
                    export_data,
                    x="Format",
                    y="Actions"
                )

            else:
                st.info(
                    "No export activity recorded."
                )

            st.caption(
                "Counts download button actions, "
                "not confirmed file delivery."
            )

    st.divider()

    st.subheader(
        "System Testing Overview"
    )

    results = st.session_state.test_results

    if results:
        passed = sum(
            result["Status"] == "PASS"
            for result in results
        )

        failed = len(results) - passed

        show_metrics([
            ("Total Tests", len(results)),
            ("Passed", passed),
            ("Failed", failed),
            (
                "Success Rate",
                f"{passed / len(results):.1%}"
            )
        ])

        st.progress(
            passed / len(results)
        )

        st.caption(
            "Last test: "
            + str(st.session_state.test_timestamp)
        )

    else:
        st.info(
            "Open System Testing and Diagnostics "
            "to run automated functional tests."
        )

    st.divider()

    st.subheader(
        "Recent Registrations"
    )

    if records:
        recent = sort_records(
            records,
            "Newest First"
        )[:5]

        show_dataframe(
            build_export_dataframe(recent)[[
                "Creator Name",
                "Work Title",
                "Media Category",
                "Registration Date",
                "Block Index"
            ]]
        )

    else:
        st.info(
            "No digital works registered."
        )

    st.divider()

    st.subheader("System Resources")

    used_bytes = sum(
        len(r.get("file_bytes", b""))
        for r in records
    )

    st.metric(
        "Registered File Storage",
        f"{used_bytes / 1024 / 1024:.2f} MB"
    )

    st.progress(
        min(
            used_bytes / TOTAL_BYTES,
            1.0
        )
    )

    st.caption(
        "100 MB registered-file limit per session. "
        "Actual application memory usage may be higher."
    )


# =========================================
# 26. COPYRIGHT REGISTRATION
# =========================================

def register_page():
    st.header("Register Copyright")

    st.caption(
        "Register digital works using SHA-256."
    )

    report = validate_blockchain(
        st.session_state.blockchain
    )

    if not report["is_valid"]:
        st.error(
            "Registration blocked. Blockchain is invalid."
        )

        return

    with st.form("registration_form"):
        col1, col2 = st.columns(2)

        creator = col1.text_input(
            "Creator Name",
            max_chars=150
        )

        title = col2.text_input(
            "Work Title",
            max_chars=200
        )

        category = st.selectbox(
            "Media Category",
            CATEGORIES,
            index=None,
            placeholder="Select a media category"
        )

        description = st.text_area(
            "Description",
            max_chars=2000
        )

        uploaded = st.file_uploader(
            "Upload Digital Work",
            type=FORMATS
        )

        declaration = st.checkbox(
            "I declare that I am authorized "
            "to register this work."
        )

        submitted = st.form_submit_button(
            "Register Copyright",
            type="primary",
            width="stretch"
        )

    if submitted:
        error = validate_file(uploaded)

        if not creator.strip() or not title.strip():
            st.error(
                "Creator name and work title are required."
            )
            return

        if category is None:
            st.error(
                "Please select a media category."
            )
            return

        if error:
            st.error(error)
            return

        if not declaration:
            st.error(
                "Please confirm the copyright declaration."
            )
            return

        file_bytes = uploaded.getvalue()

        fingerprint = generate_fingerprint(
            file_bytes
        )

        duplicate = find_duplicate(
            st.session_state.records,
            fingerprint
        )

        if duplicate:
            st.warning(
                "Duplicate registration detected."
            )

            display_registration_details(
                duplicate
            )

            block = find_registration_block(
                duplicate["registration_id"]
            )

            if block:
                display_block_details(block)

            return

        used = sum(
            len(r.get("file_bytes", b""))
            for r in st.session_state.records
        )

        if used + len(file_bytes) > TOTAL_BYTES:
            st.error(
                "Session storage limit exceeded."
            )
            return

        record = {
            "registration_id": str(uuid.uuid4()),
            "sha256": fingerprint,
            "creator": creator.strip(),
            "title": title.strip(),
            "category": category,
            "description": description.strip(),
            "file_name": uploaded.name,
            "file_type": uploaded.type or "Unknown",
            "file_size": len(file_bytes),
            "file_bytes": file_bytes,
            "declaration": declaration,
            "registration_time": current_timestamp()
        }

        block = create_registration_block(
            record,
            st.session_state.blockchain
        )

        record["block_index"] = block["index"]
        record["block_hash"] = block["hash"]

        candidate_chain = (
            st.session_state.blockchain
            + [block]
        )

        if not validate_blockchain(
            candidate_chain
        )["is_valid"]:
            st.error(
                "Registration failed integrity validation."
            )
            return

        st.session_state.records.append(record)

        st.session_state.blockchain.append(block)

        clear_simulation()

        st.session_state.export_bundle = None
        st.session_state.export_signature = None

        st.success(
            "Copyright registration successful."
        )

        display_registration_details(record)

        display_block_details(block)

        valid, message, _ = validate_certificate_record(
            record
        )

        if valid:
            st.success(
                "Copyright certificate is available."
            )

            st.code(
                generate_certificate_id(record),
                language=None
            )

        else:
            st.warning(message)

    st.divider()

    st.subheader(
        "Registration Overview"
    )

    show_metrics([
        (
            "Total Registered Works",
            len(st.session_state.records)
        ),
        (
            "Blockchain Blocks",
            len(st.session_state.blockchain)
        )
    ])

    if st.session_state.records:
        show_dataframe(
            build_export_dataframe(
                st.session_state.records
            )[[
                "Creator Name",
                "Work Title",
                "Registration Date"
            ]]
        )


# =========================================
# 27. REGISTRATION RECORDS
# =========================================

def records_page():
    st.header("Registration Records")

    records, filters = record_filter_controls(
        "records"
    )

    show_metrics([
        (
            "Total Registrations",
            len(st.session_state.records)
        ),
        ("Matching Records", len(records)),
        (
            "Blockchain Blocks",
            len(st.session_state.blockchain)
        )
    ])

    if not records:
        st.info(
            "No matching registration records."
        )
        return

    dataframe = build_export_dataframe(
        records
    )

    dataframe.insert(
        0,
        "No.",
        range(1, len(dataframe) + 1)
    )

    show_dataframe(dataframe)

    lookup = {
        r["registration_id"]: r
        for r in records
    }

    selected = st.selectbox(
        "View Registration Details",
        list(lookup),
        format_func=lambda key: (
            lookup[key]["title"]
            + " | "
            + lookup[key]["creator"]
            + " | "
            + key[:8]
        )
    )

    with st.expander(
        "Selected Registration",
        expanded=True
    ):
        display_registration_details(
            lookup[selected]
        )


# =========================================
# 28. COPYRIGHT VERIFICATION
# =========================================

def verify_page():
    st.header("Verify Copyright")

    with st.form("verification_form"):
        uploaded = st.file_uploader(
            "Upload File for Verification",
            type=FORMATS
        )

        submitted = st.form_submit_button(
            "Verify Copyright",
            type="primary"
        )

    if not submitted:
        return

    error = validate_file(uploaded)

    if error:
        st.error(error)
        return

    fingerprint = generate_fingerprint(
        uploaded.getvalue()
    )

    st.caption("Uploaded File SHA-256")

    st.code(
        fingerprint,
        language=None
    )

    match = find_duplicate(
        st.session_state.records,
        fingerprint
    )

    if match is None:
        st.warning(
            "NO MATCH FOUND."
        )

        st.info(
            "The exact file is not registered "
            "in this session."
        )

        return

    st.success(
        "MATCH FOUND - Identical digital fingerprint."
    )

    display_registration_details(match)

    report = validate_blockchain(
        st.session_state.blockchain
    )

    if report["is_valid"]:
        block = find_registration_block(
            match["registration_id"]
        )

        if block:
            display_block_details(block)

    valid, message, block = validate_certificate_record(
        match,
        report
    )

    if valid:
        st.success(
            "Registration and certificate metadata validated."
        )

        st.code(
            generate_certificate_id(match),
            language=None
        )

    else:
        st.warning(message)

    st.caption(
        "A matching fingerprint indicates identical "
        "file content, not legal copyright ownership."
    )


# =========================================
# 29. BLOCKCHAIN EXPLORER
# =========================================

def blockchain_explorer_page():
    st.header("Blockchain Explorer")

    blockchain = st.session_state.blockchain

    report = validate_blockchain(
        blockchain
    )

    if not report["is_valid"]:
        st.error(
            "Original blockchain is invalid."
        )
        return

    display_blockchain_statistics(
        blockchain
    )

    st.divider()

    st.subheader(
        "Blockchain Visualization"
    )

    page_count = max(
        1,
        (len(blockchain) + 5) // 6
    )

    selected_page = st.selectbox(
        "Visualization Page",
        range(1, page_count + 1)
    )

    start = (selected_page - 1) * 6

    for block in blockchain[start:start + 6]:
        with st.container(border=True):
            st.markdown(
                f'**Block #{block["index"]} | '
                f'{block["block_type"]}**'
            )

            st.write(
                block["data"].get(
                    "title",
                    "Copyright Ledger Genesis Block"
                )
            )

            st.caption(
                "Previous: "
                + block["previous_hash"][:24]
                + "..."
            )

            st.caption(
                "Current: "
                + block["hash"][:24]
                + "..."
            )

        if block["index"] < len(blockchain) - 1:
            st.caption(
                "↓ Linked to next block"
            )

    st.divider()

    st.subheader("Search Blockchain")

    col1, col2 = st.columns(2)

    keyword = col1.text_input(
        "Search Block Index, Hash or UUID"
    ).strip().casefold()

    block_type = col2.selectbox(
        "Block Type",
        ["All Blocks", "Genesis", "Registration"]
    )

    filtered = [
        block for block in blockchain
        if (
            block_type == "All Blocks"
            or block["block_type"] == block_type
        )
        and (
            not keyword
            or keyword == str(block["index"])
            or keyword in block["hash"].casefold()
            or keyword in block["previous_hash"].casefold()
            or keyword in str(
                block["data"].get(
                    "registration_id", ""
                )
            ).casefold()
        )
    ]

    st.metric(
        "Matching Blocks",
        len(filtered)
    )

    if not filtered:
        st.info("No matching blocks.")
        return

    show_dataframe(
        build_block_table(filtered)
    )

    lookup = {
        block["index"]: block
        for block in filtered
    }

    selected = st.selectbox(
        "Select Block",
        list(lookup),
        format_func=lambda index: (
            f'Block #{index} | '
            f'{lookup[index]["block_type"]}'
        )
    )

    block = lookup[selected]

    display_block_details(block)

    with st.expander(
        "Block Registration Data"
    ):
        st.json(block["data"])

    with st.expander(
        "Selected Block JSON"
    ):
        st.json(block)

    if st.checkbox(
        "Show Complete Blockchain JSON"
    ):
        st.json(blockchain)


# =========================================
# 30. BLOCKCHAIN INTEGRITY
# =========================================

def blockchain_integrity_page():
    st.header("Blockchain Integrity")

    original = st.session_state.blockchain

    report = validate_blockchain(original)

    st.subheader(
        "Original Blockchain Validation"
    )

    display_integrity_statistics(report)

    st.button(
        "Validate Original Blockchain"
    )

    display_validation_results(report)

    st.divider()

    st.subheader(
        "Safe Tampering Simulation"
    )

    st.info(
        "The simulation modifies an independent copy "
        "of the blockchain."
    )

    if not report["is_valid"]:
        st.error(
            "Simulation requires a valid original blockchain."
        )
        return

    if len(original) < 2:
        st.warning(
            "Register at least one digital work first."
        )
        return

    position = st.selectbox(
        "Select Registration Block",
        range(1, len(original)),
        format_func=lambda i: (
            f'Block #{i} | '
            f'{original[i]["data"].get("title", "")}'
        )
    )

    fields = {
        "Creator Name": "creator",
        "Work Title": "title",
        "Description": "description"
    }

    field_label = st.selectbox(
        "Field to Modify",
        list(fields),
        index=1
    )

    field = fields[field_label]

    original_value = original[position]["data"].get(
        field, ""
    )

    st.markdown("**Original Value:**")
    st.text(str(original_value))

    modified = st.text_area(
        "Modified Value",
        max_chars=2000
    )

    col1, col2 = st.columns(2)

    simulate = col1.button(
        "Run Safe Tampering Simulation",
        type="primary"
    )

    col2.button(
        "Reset Simulation",
        on_click=clear_simulation
    )

    if simulate:
        if not modified.strip():
            st.error(
                "Enter a modified value."
            )
            return

        try:
            records_before = deepcopy(
                st.session_state.records
            )

            chain_before = deepcopy(original)

            simulated = simulate_tampering(
                original,
                position,
                field,
                modified.strip()
            )

            st.session_state.tampered_blockchain = (
                simulated
            )

            st.session_state.tampering_baseline = (
                chain_before
            )

            st.session_state.tampering_details = {
                "position": position,
                "field": field,
                "original_value": original_value,
                "modified_value": modified.strip(),
                "simulation_time": current_timestamp()
            }

            st.session_state.original_protected = (
                records_before == st.session_state.records
                and chain_before == original
            )

        except Exception as error:
            st.error(
                f"Simulation failed: {error}"
            )

    simulated = st.session_state.tampered_blockchain

    if simulated is None:
        return

    if st.session_state.tampering_baseline != original:
        st.warning(
            "Original blockchain changed. Reset simulation."
        )
        return

    st.subheader(
        "Simulated Blockchain Results"
    )

    simulated_report = validate_blockchain(
        simulated
    )

    display_integrity_statistics(
        simulated_report
    )

    st.json(
        st.session_state.tampering_details
    )

    display_validation_results(
        simulated_report
    )

    show_dataframe(
        pd.DataFrame([
            {
                "Blockchain": "Original",
                "Status": (
                    "VALID" if report["is_valid"]
                    else "INVALID"
                ),
                "Valid Blocks": report["valid_blocks"],
                "Invalid Blocks": report["invalid_blocks"]
            },
            {
                "Blockchain": "Simulated",
                "Status": (
                    "VALID" if simulated_report["is_valid"]
                    else "INVALID"
                ),
                "Valid Blocks": simulated_report["valid_blocks"],
                "Invalid Blocks": simulated_report["invalid_blocks"]
            }
        ])
    )

    if (
        st.session_state.original_protected
        and original == st.session_state.tampering_baseline
        and report["is_valid"]
    ):
        st.success(
            "Original blockchain and registration "
            "data protected during simulation."
        )

    else:
        st.error(
            "Original data protection check failed."
        )

    with st.expander(
        "Original Blockchain JSON"
    ):
        st.json(original)

    with st.expander(
        "Simulated Blockchain JSON"
    ):
        st.json(simulated)

    st.caption(
        "This centralized hash-chain simulation detects "
        "selected modifications but cannot prevent a "
        "complete chain rewrite with recalculated hashes."
    )


# =========================================
# 31. COPYRIGHT CERTIFICATE
# =========================================

def copyright_certificate_page():
    st.header("Copyright Certificate")

    records = st.session_state.records

    report = validate_blockchain(
        st.session_state.blockchain
    )

    show_metrics([
        ("Registered Works", len(records)),
        (
            "Available Certificates",
            count_available_certificates(report)
        ),
        (
            "Blockchain Status",
            "VALID" if report["is_valid"] else "INVALID"
        )
    ])

    if not report["is_valid"]:
        st.error(
            "Certificate generation blocked."
        )
        return

    if not records:
        st.info(
            "Register a digital work first."
        )
        return

    keyword = st.text_input(
        "Search Certificate by Creator, Title, UUID or Hash"
    )

    matching = search_records(
        records,
        keyword
    )

    st.caption(
        f"{len(matching)} matching registrations"
    )

    if not matching:
        st.warning(
            "No matching registrations."
        )
        return

    lookup = {
        r["registration_id"]: r
        for r in matching
    }

    selected = st.selectbox(
        "Select Registered Work",
        list(lookup),
        format_func=lambda key: (
            lookup[key]["title"]
            + " | "
            + lookup[key]["creator"]
            + " | "
            + key[:8]
        )
    )

    record = lookup[selected]

    valid, message, block = validate_certificate_record(
        record,
        report
    )

    if not valid:
        st.error(message)
        return

    st.success(message)

    try:
        records_before = deepcopy(records)

        chain_before = deepcopy(
            st.session_state.blockchain
        )

        qr_bytes = generate_certificate_qr(
            record,
            block
        )

        pdf_bytes = generate_certificate_pdf(
            record,
            block
        )

        if (
            records_before != st.session_state.records
            or chain_before != st.session_state.blockchain
        ):
            st.error(
                "Original data protection check failed."
            )
            return

        with st.container(border=True):
            st.subheader(
                "Certificate of Registration"
            )

            st.caption("COPYRIGHT LEDGER")

            st.markdown(
                "**Registered Creator**"
            )

            st.text(record["creator"])

            st.markdown(
                "**Registered Digital Work**"
            )

            st.text(record["title"])

            st.caption("Certificate ID")

            st.code(
                generate_certificate_id(record),
                language=None
            )

            display_registration_details(record)

            display_block_details(block)

            col1, col2 = st.columns([1, 2])

            col1.image(
                qr_bytes,
                width=200,
                caption="Certificate QR Code"
            )

            col2.success(
                "Blockchain Integrity: VALID"
            )

            col2.write(
                "Scan the QR Code to read metadata."
            )

        with st.expander(
            "QR Code Metadata"
        ):
            st.json(
                certificate_metadata(
                    record,
                    block
                )
            )

        certificate_id = generate_certificate_id(
            record
        )

        col1, col2 = st.columns(2)

        col1.download_button(
            "Download PDF Certificate",
            data=pdf_bytes,
            file_name=certificate_id + ".pdf",
            mime="application/pdf",
            width="stretch"
        )

        col2.download_button(
            "Download QR Code",
            data=qr_bytes,
            file_name=certificate_id + "_QR.png",
            mime="image/png",
            width="stretch"
        )

        st.success(
            "Original registration data remains unchanged."
        )

        st.warning(
            "Academic prototype only. This certificate "
            "is not official legal proof of copyright ownership."
        )

    except Exception as error:
        st.error(
            f"Certificate generation failed: {error}"
        )


# =========================================
# 32. DATA EXPORT AND REPORTING
# =========================================

def data_export_page():
    st.header("Data Export and Reporting")

    report = validate_blockchain(
        st.session_state.blockchain
    )

    if not report["is_valid"]:
        st.error(
            "Export blocked because blockchain is invalid."
        )
        return

    history = st.session_state.export_history

    show_metrics([
        (
            "Registered Works",
            len(st.session_state.records)
        ),
        ("Export Actions", len(history)),
        ("Available Formats", 5)
    ])

    st.divider()

    scope = st.radio(
        "Export Scope",
        ["All Records", "Filtered Records"],
        horizontal=True
    )

    if scope == "Filtered Records":
        records, filters = record_filter_controls(
            "export"
        )

    else:
        records = list(
            st.session_state.records
        )

        filters = {}

    filters["scope"] = scope

    st.metric(
        "Selected Records",
        len(records)
    )

    show_dataframe(
        build_export_dataframe(records)
    )

    st.caption(
        "Registration exports follow selected filters. "
        "Blockchain JSON contains the complete original chain."
    )

    signature = export_signature(
        records,
        st.session_state.blockchain,
        filters
    )

    if st.session_state.export_signature != signature:
        st.session_state.export_bundle = None

    if st.button(
        "Prepare Export Files",
        type="primary",
        width="stretch"
    ):
        try:
            with st.spinner(
                "Preparing export files..."
            ):
                bundle = prepare_export_bundle(
                    records,
                    filters
                )

            st.session_state.export_bundle = bundle

            st.session_state.export_signature = (
                signature
            )

            st.success(
                "Export files prepared successfully."
            )

        except Exception as error:
            st.session_state.export_bundle = None

            st.error(
                f"Export preparation failed: {error}"
            )

    bundle = st.session_state.export_bundle

    if bundle is not None:
        timestamp = export_timestamp()

        configurations = [
            (
                "CSV",
                "registrations.csv",
                "text/csv"
            ),
            (
                "Excel",
                "registrations.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ),
            (
                "Registration JSON",
                "registrations.json",
                "application/json"
            ),
            (
                "Blockchain JSON",
                "blockchain.json",
                "application/json"
            ),
            (
                "PDF Report",
                "registration_report.pdf",
                "application/pdf"
            )
        ]

        st.subheader(
            "Download Export Files"
        )

        columns = st.columns(2)

        for index, configuration in enumerate(
            configurations
        ):
            name, filename, mime = configuration

            count = (
                len(st.session_state.blockchain)
                if name == "Blockchain JSON"
                else len(records)
            )

            columns[index % 2].download_button(
                label=f"Download {name}",
                data=bundle[name],
                file_name=timestamp + "_" + filename,
                mime=mime,
                key="download_export_" + str(index),
                on_click=record_export_activity,
                args=(
                    name,
                    count,
                    "Full Blockchain"
                    if name == "Blockchain JSON"
                    else scope
                ),
                width="stretch"
            )

        st.success(
            "Export preparation did not modify original data."
        )

    st.divider()

    st.subheader(
        "Export Activity History"
    )

    if history:
        dataframe = pd.DataFrame(history)

        show_dataframe(dataframe)

        statistics = (
            dataframe["Format"]
            .value_counts()
            .rename_axis("Format")
            .reset_index(name="Actions")
        )

        st.bar_chart(
            statistics,
            x="Format",
            y="Actions"
        )

    else:
        st.info(
            "No export activity recorded."
        )

    st.caption(
        "Export history records download button actions, "
        "not confirmed file delivery."
    )


# =========================================
# 33. ABOUT SYSTEM
# =========================================

def about_page():
    st.header("About System")

    st.subheader("Copyright Ledger")

    st.caption(
        f"Digital Media Protection System | Version {VERSION}"
    )

    st.markdown(
        """
        ### Development Stage

        STEP 18 - System Testing and Final Validation

        ### Main Features

        - Digital copyright registration
        - SHA-256 digital fingerprints
        - Duplicate registration prevention
        - Registration search, filter and sorting
        - Copyright verification
        - Blockchain simulation and explorer
        - Blockchain integrity validation
        - Safe tampering simulation
        - PDF copyright certificates
        - Certificate QR Codes
        - CSV, Excel, JSON and PDF exports
        - Filtered data reporting
        - Modern dashboard and KPI cards
        - Registration and blockchain analytics
        - Certificate and export statistics
        - Light and dark mode compatibility
        - Automated functional testing
        - Environment diagnostics
        - Testing reports
        - Deployment readiness assessment

        ### Technology Stack

        - Python 3.13
        - Streamlit 1.51.0
        - NumPy 2.2.6
        - Pandas 2.2.3
        - ReportLab
        - QRCode
        - Pillow
        - OpenPyXL
        - Python hashlib

        ### System Limitations

        - All data is stored temporarily in session state.
        - No permanent database is used.
        - The blockchain is a centralized simulation.
        - SHA-256 detects exact file matches.
        - File extensions do not establish authenticity.
        - QR Codes contain metadata rather than a public
          verification website.
        - PDF fonts may not support every Unicode character.
        - Certificates do not establish legal copyright ownership.
        - Automated tests do not constitute a complete
          cybersecurity assessment.
        - PDF signature checks do not verify visual layout.
        - QR image checks do not prove successful decoding.
        - Manual browser and cloud deployment testing
          remain necessary.
        """
    )

    st.divider()

    st.markdown(
        "### Technical Reference"
    )

    st.markdown(
        "[NIST FIPS 180-4: Secure Hash Standard]"
        "(https://doi.org/10.6028/NIST.FIPS.180-4)"
    )


# =========================================
# 34. PROFESSIONAL SIDEBAR
# =========================================

with st.sidebar:
    st.title("© Copyright Ledger")

    st.caption(
        "Digital Media Protection System"
    )

    st.divider()

    st.markdown("### Navigation")

    page = st.radio(
        "Application Pages",
        [
            "Dashboard",
            "Register Copyright",
            "Registration Records",
            "Verify Copyright",
            "Blockchain Explorer",
            "Blockchain Integrity",
            "Copyright Certificate",
            "Data Export and Reporting",
            "System Testing and Diagnostics",
            "About System"
        ],
        label_visibility="collapsed"
    )

    st.divider()

    st.markdown("### System Overview")

    sidebar_records = st.empty()
    sidebar_blocks = st.empty()
    sidebar_certificates = st.empty()
    sidebar_integrity = st.empty()
    sidebar_tests = st.empty()

    st.divider()

    with st.expander("System Features"):
        st.write("✓ SHA-256 Fingerprinting")
        st.write("✓ Duplicate Detection")
        st.write("✓ Copyright Verification")
        st.write("✓ Blockchain Simulation")
        st.write("✓ Integrity Validation")
        st.write("✓ Safe Tampering Simulation")
        st.write("✓ PDF Certificates")
        st.write("✓ QR Code Generation")
        st.write("✓ Data Export and Reporting")
        st.write("✓ Dashboard Analytics")
        st.write("✓ Automated Functional Testing")

    with st.expander("Appearance"):
        st.write(
            "This interface follows the active Streamlit theme."
        )

        st.caption(
            "Open the Streamlit menu, select Settings, "
            "then choose Light or Dark theme."
        )

    st.divider()

    st.caption(
        f"Version {VERSION} | STEP 18"
    )

    st.caption("Academic Prototype")


# =========================================
# 35. APPLICATION HEADER
# =========================================

st.title("Copyright Ledger")

st.caption(
    f"Digital Media Protection System | Version {VERSION}"
)

st.divider()


# =========================================
# 36. PAGE ROUTING
# =========================================

pages = {
    "Dashboard": dashboard,
    "Register Copyright": register_page,
    "Registration Records": records_page,
    "Verify Copyright": verify_page,
    "Blockchain Explorer": blockchain_explorer_page,
    "Blockchain Integrity": blockchain_integrity_page,
    "Copyright Certificate": copyright_certificate_page,
    "Data Export and Reporting": data_export_page,
    "System Testing and Diagnostics": diagnostics_page,
    "About System": about_page
}

try:
    pages[page]()

except Exception as error:
    st.error(
        "An application error occurred."
    )

    st.code(
        type(error).__name__
        + ": "
        + str(error),
        language=None
    )

    st.caption(
        "Review the terminal and system diagnostics."
    )


# =========================================
# 37. LIVE SIDEBAR STATISTICS
# =========================================

final_report = validate_blockchain(
    st.session_state.blockchain
)

sidebar_records.metric(
    "Registered Works",
    len(st.session_state.records)
)

sidebar_blocks.metric(
    "Blockchain Blocks",
    final_report["total_blocks"]
)

sidebar_certificates.metric(
    "Available Certificates",
    count_available_certificates(final_report)
)

if final_report["is_valid"]:
    sidebar_integrity.success(
        "Original Blockchain: VALID"
    )

else:
    sidebar_integrity.error(
        "Original Blockchain: INVALID"
    )

results = st.session_state.test_results

if results:
    passed = sum(
        result["Status"] == "PASS"
        for result in results
    )

    if len(results) == 30 and passed == 30:
        sidebar_tests.success(
            "Functional Tests: 30/30 PASS"
        )

    else:
        sidebar_tests.warning(
            f"Functional Tests: {passed}/{len(results)} PASS"
        )

else:
    sidebar_tests.info(
        "Functional Tests: Pending"
    )


# =========================================
# 38. APPLICATION FOOTER
# =========================================

st.divider()

st.caption(
    "Copyright Ledger | Academic Prototype | 2026"
)

st.caption(
    "SHA-256 | Blockchain Integrity | PDF Certificate | "
    "QR Code | Data Export | Dashboard Analytics | "
    "System Testing"
)

st.caption(
    "All registration records and blockchain blocks "
    "are temporary and limited to the current session."
)
