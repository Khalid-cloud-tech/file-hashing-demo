"""Streamlit dashboard for FileWatch event history."""

from pathlib import Path

import pandas as pd
import streamlit as st

from hash_files import (
    DEFAULT_LOG,
    parse_log,
    render_html_report,
    render_markdown_report,
)


st.set_page_config(page_title="FileWatch Dashboard", page_icon="🛡️", layout="wide")
st.title("🛡️ FileWatch Integrity Dashboard")
st.caption("A local view of file changes and scan errors recorded by your monitor.")

log_path = Path(st.sidebar.text_input("Log file", str(DEFAULT_LOG)))
if st.sidebar.button("Refresh data"):
    st.rerun()

try:
    events = parse_log(log_path)
except (OSError, ValueError) as error:
    st.error(f"Could not read the log file: {error}")
    events = []

event_types = ["added", "modified", "deleted", "error"]
if events:
    frame = pd.DataFrame(events)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"])
    counts = frame["type"].value_counts().reindex(event_types, fill_value=0)
else:
    frame = pd.DataFrame(columns=["timestamp", "type", "path", "level", "message"])
    counts = pd.Series(0, index=event_types, dtype="int64")

metric_columns = st.columns(4)
for column, event_type in zip(metric_columns, event_types):
    column.metric(event_type.title(), int(counts[event_type]))

left, right = st.columns(2)
with left:
    st.subheader("Changes by type")
    st.bar_chart(counts.rename_axis("Change type"), height=280)
with right:
    st.subheader("Change timeline")
    if events:
        timeline = (
            frame.set_index("timestamp")
            .resample("1h")
            .size()
            .rename("Events per hour")
        )
        st.line_chart(timeline, height=280)
    else:
        st.info("No change or scan-error events are in this log yet.")

st.subheader("Latest events")
if events:
    selected_types = st.multiselect(
        "Show event types",
        event_types,
        default=event_types,
        format_func=lambda item: item.title(),
    )
    visible = frame[frame["type"].isin(selected_types)].sort_values("timestamp", ascending=False)
    st.dataframe(
        visible[["timestamp", "type", "path", "level"]].head(50),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.write("No events to display yet. Start the monitor and edit a file to create an event.")

st.subheader("Download an integrity report")
report_format = st.radio("Report format", ["Markdown", "HTML"], horizontal=True)
if report_format == "Markdown":
    report_data = render_markdown_report(events)
    filename = "integrity_report.md"
    mime = "text/markdown"
else:
    report_data = render_html_report(events)
    filename = "integrity_report.html"
    mime = "text/html"
st.download_button(
    "Download report",
    data=report_data,
    file_name=filename,
    mime=mime,
)
