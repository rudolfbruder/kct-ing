"""Shared look and helpers for the Jupyter apps (ipywidgets): the app style and uploads.

    from services.presentation.widgets import APP_STYLE, uploads
    w.HTML(APP_STYLE); box.add_class("kct-app")
    for name, data in uploads(file_upload.value): ...
"""
from __future__ import annotations

from typing import List

# Flowbite/Tailwind-like look, written as plain CSS (no Tailwind build, no CDN: works offline).
# Scoped to .kct-app; covers JupyterLab 4 / ipywidgets 8 (lm-*) and older (p-*) class names.
ORANGE, ORANGE_DARK, NAVY = "#FF6200", "#E55800", "#000066"
APP_STYLE = """
<style>
.kct-app { font-family: -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; color: #111827; gap: 10px; }
.kct-app .widget-label { color: #4B5563 !important; font-weight: 500; }
/* tabs: pills on a grey bar */
.kct-app .kct-tabs > .lm-TabBar, .kct-app .kct-tabs > .p-TabBar, .kct-app .kct-tabs .widget-tab-bar {
  background: #F3F4F6 !important; border-radius: 12px; padding: 4px !important; border: none !important;
  min-height: 0 !important; margin-bottom: 10px; }
.kct-app .kct-tabs .lm-TabBar-content, .kct-app .kct-tabs .p-TabBar-content { border: none !important; gap: 4px; }
.kct-app .kct-tabs .lm-TabBar-tab, .kct-app .kct-tabs .p-TabBar-tab {
  background: transparent !important; border: none !important; border-radius: 9px !important;
  color: #6B7280 !important; font-weight: 600; font-size: 13px; padding: 7px 16px !important;
  margin: 0 !important; min-width: 0 !important; flex: 0 0 auto !important; line-height: 1.4 !important;
  height: auto !important; transition: all .15s; }
.kct-app .kct-tabs .lm-TabBar-tab:hover, .kct-app .kct-tabs .p-TabBar-tab:hover { color: """ + ORANGE + """ !important; }
.kct-app .kct-tabs .lm-TabBar-tab.lm-mod-current, .kct-app .kct-tabs .p-TabBar-tab.p-mod-current {
  background: #FFFFFF !important; color: """ + NAVY + """ !important;
  box-shadow: 0 1px 3px rgba(0,0,0,.12), 0 1px 2px rgba(0,0,0,.06); }
.kct-app .kct-tabs .lm-TabBar-tab::before, .kct-app .kct-tabs .p-TabBar-tab::before { display: none !important; }
.kct-app .kct-tabs > .lm-TabPanel-stackedPanel, .kct-app .kct-tabs > .p-TabPanel-stackedPanel,
.kct-app .kct-tabs .widget-tab-contents {
  border: 1px solid #E5E7EB !important; border-radius: 14px !important; padding: 16px !important;
  background: #FFFFFF; box-shadow: 0 1px 2px rgba(0,0,0,.04); }
.kct-app .kct-panel { gap: 10px; }
.kct-app .kct-section { font-weight: 700; color: """ + NAVY + """; margin-top: 6px; display: flex; gap: 8px; align-items: center; }
/* buttons */
.kct-app .kct-btn {
  border-radius: 9px !important; font-weight: 600 !important; font-size: 13px !important; height: 36px !important;
  padding: 0 16px !important; width: auto !important; min-width: 0 !important; border: 1px solid #D1D5DB !important;
  background: #FFFFFF !important; color: #111827 !important; box-shadow: none !important; transition: all .15s; }
.kct-app .kct-btn:hover { background: #F9FAFB !important; border-color: #9CA3AF !important; }
.kct-app .kct-btn-primary { background: """ + ORANGE + """ !important; border-color: """ + ORANGE + """ !important;
  color: #FFFFFF !important; }
.kct-app .kct-btn-primary:hover { background: """ + ORANGE_DARK + """ !important; border-color: """ + ORANGE_DARK + """ !important; }
.kct-app .kct-btn-next { background: """ + NAVY + """ !important; border-color: """ + NAVY + """ !important;
  color: #FFFFFF !important; }
.kct-app .kct-btn-next:hover { background: #1A1A80 !important; }
.kct-app .kct-btn:focus { outline: none !important; box-shadow: 0 0 0 3px rgba(255,98,0,.25) !important; }
/* text inputs and dropdowns */
.kct-app .kct-input input, .kct-app .kct-select select {
  border-radius: 9px !important; border: 1px solid #D1D5DB !important; background-color: #F9FAFB !important;
  padding: 0 12px !important; height: 36px !important; font-size: 13px !important; color: #111827 !important; }
.kct-app .kct-input input:focus, .kct-app .kct-select select:focus {
  outline: none !important; border-color: """ + ORANGE + """ !important; box-shadow: 0 0 0 3px rgba(255,98,0,.20) !important;
  background: #FFFFFF !important; }
.kct-app .kct-input, .kct-app .kct-select { height: auto !important; }
/* dropdowns: a clear arrow on the right */
.kct-app .kct-select select { -webkit-appearance: none !important; -moz-appearance: none !important; appearance: none !important;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23FF6200' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E") !important;
  background-repeat: no-repeat !important; background-position: right 12px center !important;
  background-size: 18px !important; padding-right: 40px !important; font-weight: 500; }
.kct-app .kct-select select:hover { border-color: #FF6200 !important; }
.kct-app .kct-empty { display: flex; gap: 14px; align-items: center; justify-content: center; min-height: 110px;
  border: 2px dashed #E5E7EB; border-radius: 14px; color: #4B5563; padding: 16px; }
.kct-app .widget-hbox { gap: 8px; align-items: center; }
.kct-app .kct-hint { color: #4B5563; font-size: 13px; }
/* hand cursor on everything clickable; text cursor stays in text fields */
.kct-app .kct-tabs .lm-TabBar-tab, .kct-app .kct-tabs .p-TabBar-tab, .kct-app .kct-btn, .kct-app .kct-btn *,
.kct-app .kct-select select, .kct-app input[type=checkbox], .kct-app input[type=file], .kct-app label.widget-upload,
.kct-app .jupyter-button { cursor: pointer !important; }
.kct-app .kct-input input { cursor: text !important; }
.kct-app .kct-btn:disabled, .kct-app .jupyter-button:disabled { cursor: not-allowed !important; opacity: .55; }
</style>
"""


def uploads(value) -> List[tuple]:
    """(name, bytes) for each uploaded file; FileUpload's value differs between ipywidgets 7 and 8."""
    if isinstance(value, dict):  # ipywidgets 7: {name: {"content": bytes, ...}}
        return [(name, bytes(item["content"])) for name, item in value.items()]
    return [(item["name"], bytes(item["content"])) for item in value or ()]
