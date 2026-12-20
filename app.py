"""QueueEase: virtual tokens and a staff counter, in English and Urdu."""
from datetime import datetime, timezone
from html import escape
from importlib import reload
import json
import os
from pathlib import Path
import re
import secrets
import time
from zoneinfo import ZoneInfo

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

import queue_store
from clinic_view import show_clinic_directory
import streamlit.components.v1 as components

st.set_page_config(page_title="QueueEase | Digital Queue", page_icon="🎟️", layout="wide", initial_sidebar_state="auto")
st.markdown("""<style>
.qe-hero{position:relative;isolation:isolate;overflow:hidden;display:grid;
grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:1.55rem;align-items:center;
padding:clamp(1.2rem,4vw,2.75rem);border-radius:24px;background:linear-gradient(125deg,#103d39,#006a5c);color:#f4fff9;margin:.6rem 0 1rem}
.qe-hero:after{content:"";position:absolute;inset:-45% -7% auto auto;width:30rem;aspect-ratio:1;
border:1px solid #d8fff833;border-radius:50%;box-shadow:0 0 0 2.5rem #ffffff0b,0 0 0 5rem #ffffff08;z-index:-1}
.qe-hero .kicker{display:inline-flex;align-items:center;border:1px solid #78b9ae;border-radius:40px;
padding:.3rem .68rem;background:#124b43;color:#d0fff0;font-size:.88rem;font-weight:730}
.qe-hero h1{color:#fff!important;margin:.35rem 0 .52rem;padding:0;font-size:clamp(2.25rem,6vw,4.05rem);
line-height:1.08;letter-spacing:-.05em}
.qe-hero p{color:#e1f3eb;font-size:1.1rem;line-height:1.55;margin:0;max-width:34rem}
.qe-hero[dir=rtl] h1{letter-spacing:normal}
.qe-journey{display:grid;gap:.52rem;padding:.8rem;border-radius:16px;background:#0d483e;border:1px solid #5c9d91}
.qe-journey-row{display:flex;gap:.65rem;align-items:center;padding:.52rem;color:#effff6;font-weight:680;line-height:1.3}
.qe-journey-row+.qe-journey-row{border-top:1px solid #6fafa256}
.qe-step{display:inline-grid;place-items:center;flex:none;width:2rem;height:2rem;
background:#c9f1e2;color:#124638;border-radius:10px;font-size:.85rem;font-weight:820}
.qe-location,.qe-surface-head,.qe-ticket{border:1px solid #c6ded7;background:#f5fffb;
color:#193d36;border-radius:16px;padding:.82rem 1rem;margin:.05rem 0 .6rem}
.qe-location{display:flex;flex-wrap:wrap;gap:.36rem .68rem;color:#245146;font-size:.93rem;align-items:center}
.qe-location div{display:inline-block}.qe-location strong{font-weight:760;color:#193d36}
.qe-surface-head .qe-kicker{color:#0b6756;font-weight:800;font-size:.89rem}
.qe-surface-head h2{font-size:clamp(1.4rem,3vw,1.85rem);color:#193d36;margin:.24rem 0 .35rem;padding:0;line-height:1.22}
.qe-surface-head p,.qe-ticket p{margin:0;color:#315b52;font-size:1rem;line-height:1.47}
.qe-ticket{display:grid;grid-template-columns:1fr auto;align-items:center;gap:.8rem;
background:#e5f8f1;border-inline-start:5px solid #087663}
.qe-ticket strong{display:block;color:#123e35;font-size:clamp(1.6rem,5vw,2.2rem);line-height:1.18}
.qe-ticket .qe-state{color:#165648;background:#fff;border:1px solid #8ebcac;border-radius:20px;
padding:.33rem .62rem;font-size:.92rem;font-weight:720}
.qe-caption{font-size:.95rem}
.stApp [data-testid="stTabs"] [role="tab"]{min-height:2.8rem;padding:.3rem .68rem}
.stApp [data-testid="stTabs"] [role="tab"] p{font-size:1rem;font-weight:680}
.stApp button[kind="primary"]{background:#066c59!important;color:white!important;border-color:#066c59!important;
min-height:2.72rem;border-radius:10px!important}
.stApp button[kind="primary"]:hover{background:#045243!important;border-color:#045243!important}
.stApp button[kind="primary"]:focus-visible{outline:2px solid #169283;outline-offset:3px}
.stApp button[kind="primary"]:disabled{background:#dbe8e4!important;color:#425b55!important;border-color:#bacfc7!important}
.stApp [data-testid="stMetric"]{padding:.72rem .85rem;border:1px solid #c6ded7;
border-radius:14px;background:#f6fffb;color:#173f35}
.stApp [data-testid="stMetric"] p,.stApp [data-testid="stMetricValue"]{color:#173f35!important}
.stApp [data-testid="stMetricValue"]{font-size:clamp(1.28rem,4vw,1.88rem)!important}
.stApp [data-testid="stMetricValue"]>div{white-space:normal;overflow-wrap:anywhere}
/* QueueEase prototype workspace: white sidebar, quiet canvas and structured cards. */
.stApp [data-testid="stMain"]{background:#f4f8f7;color:#183b35}
.stApp [data-testid="stMainBlockContainer"]{max-width:1210px;padding-top:1.75rem}
.stApp [data-testid="stHeader"]{background:#f4f8f7}
.stApp [data-testid="stSidebar"]{background:#fff;border-inline-end:1px solid #d8e6e0;}
.stApp [data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-block-start:.35rem}
.stApp [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stSidebar"] [data-testid="stRadio"] p,
.stApp [data-testid="stMain"] [data-testid="stMarkdownContainer"]>p,
.stApp [data-testid="stMain"] [data-testid="stWidgetLabel"] p{color:#254a40}
.stApp [data-testid="stMain"] h2,.stApp [data-testid="stMain"] h3{color:#173e34}
.stApp [data-testid="stMain"] [data-testid="stCaptionContainer"] p{color:#4c655e}
.stApp [data-testid="stMain"] [data-testid="stExpander"] summary{background:#fff;color:#20483d}
.stApp [data-testid="stMain"] [data-testid="stExpander"] summary p{color:#20483d}
.stApp [data-testid="stMain"] [data-testid="stExpander"] details{background:#fff;border-color:#d0e0d8}
.stApp [data-testid="stMain"] [data-testid="stTextInput"] input{background:white;color:#153e33}
.stApp [data-testid="stMain"] [data-baseweb="input"]{background:white;border-color:#bed3ca}
.stApp [data-testid="stMain"] [data-testid="stForm"]{background:#fff;border-color:#cddfd6}
.stApp [data-testid="stMain"] button[kind="secondary"]{background:#fff;color:#1a493b;border-color:#bdd4c9}
.stApp [data-testid="stMain"] button[kind="secondary"]:hover{background:#e8f6ef}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button{
justify-content:flex-start;min-height:2.22rem;background:#fff;color:#2a584a;border:1px solid transparent;border-radius:9px}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button p{color:inherit;font-weight:660}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]{
background:#dff3ec!important;color:#075a48!important;border:1px solid #b6dfd0!important}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"]:hover{background:#edf8f2}
.stApp [data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.35rem}
.qe-brand{display:flex;align-items:center;gap:.58rem;margin:.45rem 0 1rem;color:#173c34;font-weight:810;font-size:1.38rem}
.qe-brand svg{width:34px;height:34px;flex:none}
.qe-nav-caption{color:#497264;font-size:.81rem;letter-spacing:.05em;font-weight:770;margin:.6rem 0 .17rem}
.qe-topline{display:flex;align-items:center;justify-content:space-between;gap:.6rem;flex-wrap:wrap;
background:#fff;border:1px solid #d5e4dd;border-radius:14px;padding:.72rem .95rem;color:#204a3d;margin:0 0 .35rem}
.qe-demo-tag,.qe-preview-tag{display:inline-flex;padding:.2rem .58rem;border:1px solid #a8ccbe;
border-radius:30px;background:#e9f7ef;color:#195c49;font-size:.86rem;font-weight:710}
.qe-surface-head{background:white}
.qe-panel{padding:.9rem 1.05rem;border:1px solid #c9dbd2;border-radius:16px;background:#fff;color:#22473f;margin:.35rem 0 .6rem}
.qe-panel h3,.qe-panel p{margin:.35rem 0;padding:0;white-space:normal}
.qe-panel h3{font-size:1.16rem;line-height:1.3}
.qe-panel p{color:#3d6458;line-height:1.46}
.qe-stub{border:1.5px dashed #8db3a4;border-radius:12px;background:#f9fffb;color:#325b50;padding:.75rem .9rem;margin:.25rem 0}
.qe-stub strong{color:#275849}
.qe-board-panel{max-width:72rem;margin-inline:auto}
.qe-ticket{background:linear-gradient(125deg,#103d39,#077d6a);border-color:#0b6154;color:#fff}
.qe-ticket strong,.qe-ticket p{color:#f4fff8}
@media(max-width:690px){.stApp [data-testid="stMainBlockContainer"]{padding-top:1.35rem}}
@media(max-width:690px){.qe-hero{grid-template-columns:1fr;gap:.8rem}.qe-journey{gap:0}
.qe-journey-row{padding:.39rem}.qe-ticket{grid-template-columns:1fr auto}.qe-state{max-width:8rem}}
.st-key-qe_welcome_actions h3{margin:0 0 .35rem;font-size:1.19rem}
.st-key-qe_welcome_actions button{min-height:2.65rem}
@media(max-width:767px){
  .st-key-qe_welcome_actions [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important}
  .st-key-qe_welcome_actions [data-testid="stColumn"]{min-width:0;width:100%!important;flex:1 1 100%!important}
}
/* A calm blue canvas, with recognizable colors for different actions. */
.stApp [data-testid="stMain"]{
background:radial-gradient(ellipse at 94% 0%,#dbeafc 0%,transparent 36rem),linear-gradient(155deg,#eaf3ff,#f6faff 68%,#ecf5ff);color:#142b49}
.stApp [data-testid="stHeader"]{background:#eaf3ff}
.stApp [data-testid="stSidebar"]{background:#f5f9ff;border-color:#c9dcef}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button{background:#f5f9ff;color:#224369}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]{background:#dbeaff!important;color:#143a6b!important;border-color:#b3cef1!important}
.qe-brand,.qe-nav-caption{color:#23476f}
.qe-topline{border-color:#c5d9f1;background:#f5faff;color:#16385f}
.qe-topline strong{color:#16385f}
.qe-hero{background:radial-gradient(ellipse at 100% 0%,#315f9f 0%,transparent 62%),linear-gradient(135deg,#14294a,#1c4b84);border:1px solid #214f83}
.qe-hero .kicker{background:#244c81;border-color:#7da7dc;color:#f2f8ff}
.qe-hero p{color:#edf5ff}
.qe-journey{background:#1c3d68;border-color:#5e83b7}
.qe-journey-row{color:#f0f7ff}
.qe-journey-row+.qe-journey-row{border-color:#759acc66}
.qe-step{background:#d9e9ff;color:#193d6c}
.st-key-qe_card_visit,.st-key-qe_view_visitor{--qe-accent:#174b90;--qe-paper:#e3efff;--qe-ink:#18395d;--qe-edge:#a9c5eb}
.st-key-qe_card_ticket,.st-key-qe_view_ticket{--qe-accent:#574190;--qe-paper:#f0eaff;--qe-ink:#402c6a;--qe-edge:#c9b9e9}
.st-key-qe_card_practice,.st-key-qe_view_practice{--qe-accent:#136456;--qe-paper:#ddf5ed;--qe-ink:#124e45;--qe-edge:#9dcfbe}
.st-key-qe_view_clinics{--qe-accent:#16616d;--qe-paper:#dff4f7;--qe-ink:#133d52;--qe-edge:#a6d3dc}
.st-key-qe_view_board{--qe-accent:#85500f;--qe-paper:#fff2d9;--qe-ink:#563607;--qe-edge:#e4c284}
.st-key-qe_view_staff,.st-key-qe_view_admin{--qe-accent:#823e5f;--qe-paper:#fae9f1;--qe-ink:#622d49;--qe-edge:#dab2c8}
.st-key-qe_welcome_actions :is(.st-key-qe_card_visit,.st-key-qe_card_ticket,.st-key-qe_card_practice){
background:linear-gradient(145deg,var(--qe-paper),#fff);border:1px solid var(--qe-edge);
border-block-start:4px solid var(--qe-accent);border-radius:19px;padding:1rem 1.05rem;
box-shadow:0 6px 18px #193f7110;min-width:0}
.qe-action-icon{display:grid;place-items:center;width:2.55rem;height:2.55rem;border-radius:.82rem;
background:var(--qe-paper);color:var(--qe-accent);border:1px solid var(--qe-edge)}
.qe-action-icon svg{width:1.4rem;height:1.4rem}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions h3{font-size:1.34rem;color:var(--qe-ink,#142b49);margin:0}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions [data-testid="stMarkdownContainer"]>p{color:var(--qe-ink,#142b49);line-height:1.5}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions button:not(:disabled){
background:var(--qe-accent)!important;border-color:var(--qe-accent)!important;color:#fff!important;
border-radius:12px!important;min-height:3rem;padding:.5rem .6rem}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions button p{color:inherit!important;
font-size:clamp(1rem,2.7vw,1.13rem);font-weight:750;line-height:1.25;white-space:normal}
.stApp [data-testid="stMain"] button:focus-visible{outline:2px solid #214e8b;outline-offset:3px}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions button:hover{filter:brightness(.88)}
.stApp [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stMain"] [data-testid="stCaptionContainer"] p{color:#2b4262}
.stApp [data-testid="stMain"] [data-testid="stMetric"]{background:var(--qe-paper,#e7f1ff);border-color:var(--qe-edge,#bdd3ef)}
.stApp [data-testid="stMain"] [data-testid="stMetric"] p,
.stApp [data-testid="stMain"] [data-testid="stMetricValue"]{color:var(--qe-ink,#16375d)!important}
.qe-surface-head,.qe-location,.qe-panel,.qe-stub{background:var(--qe-paper,#e6f0ff);
border-color:var(--qe-edge,#c1d6f2);color:var(--qe-ink,#183b65);border-radius:18px}
.qe-surface-head{border-inline-start:5px solid var(--qe-accent,#24598e);padding:1rem 1.1rem}
.qe-surface-head .qe-kicker,.qe-surface-head h2,.qe-surface-head p,.qe-location strong,.qe-panel p,.qe-stub strong{
color:var(--qe-ink,#183b65)!important}
.qe-ticket{background:linear-gradient(130deg,var(--qe-accent,#174b90),#263458);border-color:var(--qe-accent,#174b90)}
.stApp [data-testid="stMain"] [data-testid="stExpander"] details{border-color:var(--qe-edge,#c5d7ee);border-radius:12px}
.stApp [data-testid="stMain"] [data-testid="stExpander"] summary{background:var(--qe-paper,#e8f2ff)}
.stApp [data-testid="stMain"] [data-testid="stExpander"] summary p{color:var(--qe-ink,#183b65);font-weight:670}
.stApp [data-testid="stMain"] [data-testid="stForm"]{
border:1px solid var(--qe-edge,#c6d8ef);border-radius:16px;background:#fff}
.stApp [data-testid="stMain"] [data-testid="stTextInput"] input{color:#172f50}
.stApp [data-testid="stMain"] [data-baseweb="input"]{border-color:#b4cbe7}
.stApp [data-testid="stMain"] button[kind="primary"]:not(:disabled){
background:var(--qe-accent,#174b90)!important;border-color:var(--qe-accent,#174b90)!important;color:#fff!important}
.stApp [data-testid="stMain"] button[kind="primary"] p{color:inherit!important}
@media(min-width:768px){
.st-key-qe_welcome_actions [data-testid="stColumn"]{display:flex}
.st-key-qe_welcome_actions :is(.st-key-qe_card_visit,.st-key-qe_card_ticket,.st-key-qe_card_practice){min-height:12.75rem}
}
@media(min-width:768px){
.qe-hero{padding:1.35rem 2rem;margin-top:0}
.st-key-qe_welcome_actions [data-testid="stColumn"] [data-testid="stMarkdownContainer"]>p{min-height:3.3rem}
.qe-nav-caption{margin-bottom:.65rem!important}
}

/* QueueEase contrast theme: color is a cue, never the only label. */
.stApp [data-testid="stMain"]{
  background:radial-gradient(ellipse at 86% 0%, #dce8ff, transparent 42rem),linear-gradient(160deg,#eef4ff,#f8faff 64%,#edf8f6);
  color:#182943;
}
.stApp [data-testid="stHeader"]{background:#eef4ff;color:#182943}
.stApp [data-testid="stSidebar"]{background:#edf2fd;color:#182943;border-inline-end-color:#bdcbe4}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"]{background:transparent;color:#253d60}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button:hover{background:#dce8fb}
.qe-nav-caption{color:#334b6b;font-size:.88rem;letter-spacing:.045em}
.st-key-qe_view_compare{--qe-accent:#463988;--qe-paper:#eeebff;--qe-ink:#302455;--qe-edge:#c7bfee}
.st-key-qe_view_appointments,.st-key-qe_view_booking{--qe-accent:#075a69;--qe-paper:#e0f5fb;--qe-ink:#153f50;--qe-edge:#a6d5e1}
.st-key-qe_view_notifications{--qe-accent:#784313;--qe-paper:#fff1d9;--qe-ink:#55340f;--qe-edge:#dec18d}
.st-key-qe_view_profile,.st-key-qe_view_signin,.st-key-qe_view_register{--qe-accent:#174b90;--qe-paper:#e5efff;--qe-ink:#18395d;--qe-edge:#adc5e8}
.st-key-qe_view_hospitals{--qe-accent:#166456;--qe-paper:#dff4ed;--qe-ink:#14473e;--qe-edge:#a2d1c3}
.stApp [data-testid="stMain"] :is(h1,h2,h3,h4){color:var(--qe-ink,#182943)}
.stApp :is([data-testid="stMain"],[data-testid="stSidebar"]) :is([data-testid="stCaptionContainer"],[data-testid="stWidgetLabel"]) p{
  color:#354963;font-size:.9375rem;line-height:1.5
}
.stApp [data-testid="stMain"] [data-testid="stCaptionContainer"] a{color:#1d4f8a;text-decoration:underline;text-underline-offset:.18em}
.stApp [data-testid="stMain"] [data-testid="stMarkdownContainer"] a:not([aria-hidden="true"]){text-underline-offset:.18em}
.stApp :is([data-testid="stMain"],[data-testid="stSidebar"]) :is(input,textarea)::placeholder{color:#536784;opacity:1}
.stApp [data-testid="stMain"] :is([data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTextArea"] textarea){background:#fff;color:#182943}
.stApp [data-testid="stMain"] [data-baseweb="select"] > div{background:#fff;color:#182943;border-color:#8298b5}
.stApp :is([data-testid="stMain"],[data-testid="stSidebar"]) :is(button,a,input,textarea,summary,[role="combobox"]):focus-visible{
  outline:3px solid #15568e;outline-offset:3px
}
.stApp [data-testid="stMain"] :is([data-testid="stRadio"],[data-testid="stCheckbox"],[data-testid="stToggle"]) [data-testid="stMarkdownContainer"] p{
  color:#263b57;line-height:1.45
}
.stApp [data-testid="stMain"] :is(button[kind="secondary"],a[data-testid="stLinkButton"]){
  border-radius:12px;border-color:#879cb9;min-height:2.75rem
}
.stApp [data-testid="stMain"] [data-testid="stForm"]{background:linear-gradient(160deg,#fff,var(--qe-paper,#eff5ff));border-radius:18px}
.stApp [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"],
.stApp [data-testid="stMain"] [data-testid="stVerticalBlock"][height="auto"][border="true"]{
  border-radius:18px;border-color:var(--qe-edge,#b8c9e4)
}
.stApp [data-testid="stMain"] [data-testid="stVerticalBlock"][border="true"]{
  background:linear-gradient(150deg,var(--qe-paper,#eaf1ff),#fff 80%);
  border:1px solid var(--qe-edge,#b8c9e4);
  border-inline-start:4px solid var(--qe-accent,#35609e);border-radius:18px;
  box-shadow:0 4px 12px #223a6410
}
.stApp [data-testid="stMain"] [data-testid="stMetric"]{
  min-width:0;border-radius:16px;border-inline-start:4px solid var(--qe-accent,#35609e)
}
.stApp [data-testid="stMain"] [data-testid="stMetricLabel"] p{font-size:.9375rem;white-space:normal}
.stApp [data-testid="stMain"] [data-testid="stMetricValue"]{font-size:clamp(1.26rem,3vw,1.85rem)}
.qe-topline{box-shadow:0 3px 10px #1f487914}
.qe-surface-head{box-shadow:0 4px 14px #1f3d7514}
.qe-hero h1{color:#fff!important}
.qe-action-icon{background:var(--qe-accent);color:#fff;border-color:var(--qe-accent);box-shadow:0 3px 8px #1e375624}
.qe-action-icon svg{width:1.55rem;height:1.55rem}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions :is(.st-key-qe_card_visit,.st-key-qe_card_ticket,.st-key-qe_card_practice){
  border-radius:23px;background:linear-gradient(150deg,var(--qe-paper) 15%,#fff 90%);box-shadow:0 8px 19px #233f731b
}
@media(max-width:767px){
  .st-key-qe_welcome_actions [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.8rem}
  .st-key-qe_welcome_actions [data-testid="stColumn"]{flex:1 1 100%!important;min-width:0;width:100%!important}
}

/* Readable edition: pair every colored surface with an explicit foreground. */
.stApp [data-testid="stMain"]{
  background:radial-gradient(ellipse at 0 0,#d9f4f1 0%,transparent 36rem),radial-gradient(ellipse at 100% 7%,#ece3ff 0%,transparent 40rem),#f4f7ff;
  color:#17243c
}
.stApp [data-testid="stHeader"]{color:#17243c;background:#f4f7ff}
.stApp [data-testid="stSidebar"]{background:#e9effc;color:#182942;border-inline-end:1px solid #9badcc}
.stApp [data-testid="stSidebar"] .qe-brand{
  background:#192a52;color:#fff;min-height:3.6rem;padding:.65rem .8rem;border-radius:17px
}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"]{
  color:#1b335b;min-height:2.55rem
}
.stApp [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]{
  color:#fff!important;background:#213c77!important;border-color:#213c77!important;min-height:2.55rem
}
.stApp :is([data-testid="stMain"],[data-testid="stSidebar"]) :is([data-testid="stCaptionContainer"],[data-testid="stWidgetLabel"]) p{
  color:#334665;font-size:1rem;font-weight:520;line-height:1.5
}
.stApp [data-testid="stMain"] [data-testid="stWidgetLabel"] p{font-weight:650}
.stApp [data-testid="stMain"] [data-testid="stMarkdownContainer"] a:not([aria-hidden="true"]){color:#164b8c;text-decoration:underline}
.stApp [data-testid="stMain"] [data-testid="stExpander"] summary{min-height:2.8rem;padding:.65rem .8rem}
.stApp [data-testid="stMain"] :is([data-testid="stForm"],[data-testid="stExpander"] details){
  border-color:#91a4c6;background:#fff
}
.stApp [data-testid="stMain"] [data-testid="stMetricLabel"] p{font-size:1rem;font-weight:650}
.stApp [data-testid="stMain"] [data-testid="stMetricValue"]{font-weight:740}
.stApp [data-testid="stMain"] [data-testid="stHeading"] h3{font-size:clamp(1.22rem,2.8vw,1.52rem)}
.stApp [data-testid="stMain"] :is(button[kind="primary"],button[kind="secondary"],button[kind="secondaryFormSubmit"]){min-height:2.85rem}
.stApp [data-testid="stMain"] :is(button[kind="secondary"],button[kind="secondaryFormSubmit"]){
  color:#203757;background:#fff;border-color:#8198ba
}
.stApp [data-testid="stMain"] :is(button[kind="secondary"],button[kind="secondaryFormSubmit"]):hover{background:#e2ebfb;color:#142848}
.stApp [data-testid="stMain"] button:disabled{opacity:1}
.stApp [data-testid="stMain"] button[kind="secondary"]:disabled{color:#455b78;background:#e6edf7;border-color:#95a7c1}
.qe-topline{background:#fff;border-color:#a9bad7;border-inline-start:5px solid #365bb0;border-radius:13px}
.qe-hero{
  background:radial-gradient(ellipse at 100% 4%,#435293,transparent 66%),linear-gradient(125deg,#10254c,#2d2360);
  border-color:#26396c;box-shadow:0 12px 25px #22365928
}
.qe-hero .kicker{background:#d7faec;color:#123c3b;border-color:#c2f5e3}
.qe-journey{background:#223461;border-color:#7391ca}
.qe-hero p,.qe-journey-row{color:#fff}
.qe-surface-head{padding:1.15rem 1.25rem;border-inline-start-width:7px;border-radius:20px}
.qe-surface-head h2{font-size:clamp(1.55rem,3vw,2rem)}
.st-key-qe_card_visit,.st-key-qe_view_visitor{--qe-accent:#174589;--qe-paper:#dceaff;--qe-ink:#152f52;--qe-edge:#a3bde8}
.st-key-qe_card_ticket,.st-key-qe_view_ticket{--qe-accent:#58369a;--qe-paper:#eee2ff;--qe-ink:#322050;--qe-edge:#bea7e8}
.st-key-qe_card_practice,.st-key-qe_view_practice{--qe-accent:#0d604f;--qe-paper:#d1f5e9;--qe-ink:#123e36;--qe-edge:#8ccbb9}
.st-key-qe_view_clinics{--qe-accent:#0c616d;--qe-paper:#d5f4f7;--qe-ink:#173f4c;--qe-edge:#93ccd4}
.st-key-qe_view_compare{--qe-accent:#513087;--qe-paper:#eae1ff;--qe-ink:#352253;--qe-edge:#c0ace8}
.st-key-qe_view_staff,.st-key-qe_view_admin{--qe-accent:#813451;--qe-paper:#fbe1ea;--qe-ink:#54253f;--qe-edge:#d9aac0}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions :is(.st-key-qe_card_visit,.st-key-qe_card_ticket,.st-key-qe_card_practice){
  background:var(--qe-paper);border:1px solid var(--qe-edge);border-block-start:6px solid var(--qe-accent);
  border-radius:22px;padding:1.05rem 1.1rem;box-shadow:0 6px 0 var(--qe-edge),0 12px 20px #23345e1f
}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions [data-testid="stMarkdownContainer"]>p{
  font-size:1.04rem;line-height:1.45
}
.stApp [data-testid="stMain"] .st-key-qe_welcome_actions button p{font-size:1.12rem}
.qe-action-icon{width:3rem;height:3rem;border-radius:.9rem;background:var(--qe-accent);color:#fff}
@media (max-width:767px){
  .st-key-qe_welcome_actions [data-testid="stHorizontalBlock"]{gap:1.25rem}
  .qe-hero,.qe-surface-head{padding:1rem}
  .qe-hero p{font-size:1.02rem}
}

/* Clickable page shortcuts and a prominent page object beneath them. */
.stApp [data-testid="stMain"] .st-key-qe_top_menu [data-testid="stHorizontalBlock"]{gap:.65rem}
.stApp [data-testid="stMain"] .st-key-qe_top_menu button{
  border-radius:16px;min-height:3.2rem;border:1px solid #8ba2ce;
  box-shadow:0 3px 0 #bbc9e4;margin-bottom:.15rem;padding:.4rem .6rem
}
.stApp [data-testid="stMain"] .st-key-qe_top_menu button[kind="secondary"]{background:#e7eeff;color:#17365c}
.stApp [data-testid="stMain"] .st-key-qe_top_menu :is(.st-key-qe_top_ticket,.st-key-qe_top_practice) button[kind="secondary"]{background:#eae4ff;color:#3b245f;border-color:#a99cd5}
.stApp [data-testid="stMain"] .st-key-qe_top_menu .st-key-qe_top_practice button[kind="secondary"]{background:#d6f6e9;color:#154d40;border-color:#8ac6b8}
.stApp [data-testid="stMain"] .st-key-qe_top_menu button p{white-space:normal;font-weight:720;font-size:1rem}
.stApp [data-testid="stMain"] .qe-topline{
  --qe-page:#203970;--qe-page-bg:#e4edff;
  display:flex;align-items:center;gap:.88rem;min-height:4.7rem;margin:.25rem 0 .5rem;
  border:1px solid #a7badd;border-inline-start:6px solid var(--qe-page);border-radius:19px;
  background:linear-gradient(110deg,var(--qe-page-bg),#fff 88%);padding:.72rem .95rem;color:#152748
}
.stApp [data-testid="stMain"] .qe-topline:is(.qe-page-practice,.qe-page-practice100){--qe-page:#0c5d4c;--qe-page-bg:#daf7ec}
.stApp [data-testid="stMain"] .qe-topline:is(.qe-page-ticket,.qe-page-compare){--qe-page:#50308e;--qe-page-bg:#eee5ff}
.stApp [data-testid="stMain"] .qe-topline:is(.qe-page-staff,.qe-page-admin){--qe-page:#7c3154;--qe-page-bg:#fae3ee}
.stApp [data-testid="stMain"] .qe-topline.qe-page-clinics{--qe-page:#0b6069;--qe-page-bg:#ddf6f7}
.qe-topline .qe-page-glyph{
  width:2.85rem;height:2.85rem;flex:none;display:grid;place-items:center;border-radius:14px;
  background:var(--qe-page);color:#fff;box-shadow:0 4px 8px #1d385431
}
.qe-page-glyph svg{width:1.6rem;height:1.6rem}
.qe-page-stack{display:grid;gap:.08rem;line-height:1.22}
.qe-page-stack small{font-weight:700;font-size:.84rem;color:#364e6e}
.stApp [data-testid="stMain"] .qe-page-stack strong{color:#152748;font-size:clamp(1.28rem,3vw,1.75rem);overflow-wrap:anywhere}
.st-key-qe_view_practice100{--qe-accent:#0c5d4c;--qe-paper:#daf7ec;--qe-ink:#123e36;--qe-edge:#8ccbb9}
@media (max-width:767px){
  .stApp [data-testid="stMain"] .st-key-qe_top_menu [data-testid="stHorizontalBlock"]{flex-wrap:wrap}
  .stApp [data-testid="stMain"] .st-key-qe_top_menu [data-testid="stColumn"]{flex:1 1 45%!important;width:auto!important;min-width:0}
  .stApp [data-testid="stMain"] .qe-topline{padding:.6rem .7rem;min-height:4rem}
}

/* Stack the page glyph above its label; give wrapped labels room on phones. */
.stApp [data-testid="stMain"] .st-key-qe_top_menu button{
  display:flex;flex-direction:column;justify-content:center;align-items:center;
  gap:.38rem;height:auto;min-height:4.55rem;padding:.6rem .45rem;
}
.stApp [data-testid="stMain"] .st-key-qe_top_menu button :is([data-testid="stIconMaterial"],[data-testid="stIcon"]){
  flex:none;font-size:1.45rem;line-height:1.2
}
.stApp [data-testid="stMain"] .st-key-qe_top_menu button [data-testid="stMarkdownContainer"]{
  width:100%;min-width:0
}
.stApp [data-testid="stMain"] .st-key-qe_top_menu button p{
  display:block;max-width:100%;text-align:center;overflow:visible;text-overflow:clip;
  white-space:normal;overflow-wrap:anywhere;line-height:1.3;color:inherit
}
.stApp [data-testid="stMain"] .qe-topline{
  flex-direction:column;justify-content:center;text-align:center;gap:.5rem;
  min-height:6.5rem;padding:.8rem;overflow:visible
}
.qe-topline .qe-page-glyph{margin-inline:auto}
.stApp [data-testid="stMain"] .qe-page-stack strong{white-space:normal;line-height:1.25}
.stApp [data-testid="stMain"] .st-key-qe_open_practice100 button{
  min-height:3.15rem;border-radius:16px
}
@media(max-width:767px){
  .stApp [data-testid="stMain"] .st-key-qe_top_menu [data-testid="stHorizontalBlock"]{
    display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.55rem
  }
  .stApp [data-testid="stMain"] .st-key-qe_top_menu [data-testid="stColumn"]{width:100%!important;min-width:0}
}

/* Fixed Streamlit toolbar has its own height; reserve it above the shortcut row. */
.stApp [data-testid="stMainBlockContainer"]{padding-top:4.65rem}
.stApp [data-testid="stMain"] .st-key-qe_top_menu{
  padding:.3rem .16rem .65rem;overflow:visible
}
.stApp [data-testid="stMain"] .st-key-qe_top_menu button{min-height:4.75rem;box-shadow:0 3px 0 #bbc9e4}
.stApp [data-testid="stMain"] :is([data-testid="stCaptionContainer"],[data-testid="stWidgetLabel"]) p{
  color:#203754;font-weight:620;opacity:1
}
.stApp [data-testid="stMain"] :is([data-testid="stTextInput"],[data-testid="stSelectbox"],
[data-testid="stNumberInput"]) :is(input,[data-baseweb="select"] > div){
  background:#fff;color:#162c49
}
.stApp [data-testid="stMain"] :is(input,textarea)::placeholder{color:#455975;opacity:1}
.stApp [data-baseweb="popover"] [role="listbox"]{background:#fff;color:#162c49}
.stApp [data-baseweb="popover"] [role="option"]{color:#162c49}
.stApp [data-baseweb="popover"] [role="option"][aria-selected="true"]{background:#dce8fc;color:#162c49}
.stApp [data-testid="stMain"] :is(button[kind="secondary"],button[kind="secondaryFormSubmit"]) p{color:inherit}
.stApp [data-testid="stMain"] :is(.st-key-qe_view_clinics,.st-key-qe_view_practice,.st-key-qe_view_practice100)
[data-testid="stForm"]{box-shadow:0 3px 0 #bccce2;border-color:#8299bc}
.st-key-qe_access_patient{--qe-accent:#214783;--qe-paper:#deebff;--qe-edge:#aec4e6;--qe-ink:#173455}
.st-key-qe_access_staff{--qe-accent:#67365f;--qe-paper:#f3e2f3;--qe-edge:#d2acd3;--qe-ink:#4a2346}
@media(max-width:767px){.stApp [data-testid="stMainBlockContainer"]{padding-top:4.25rem}}

/* The map search and practice counter use light buttons with dark labels. */
.stApp [data-testid="stMain"] :is(.st-key-qe_view_clinics [data-testid="stForm"],
.st-key-qe_view_practice [data-testid="stForm"],
.st-key-qe_open_practice100,
.st-key-p100_start,
.st-key-p100_generate,
.st-key-p100_slip) button{
  background:#dff4ff!important;color:#142e46!important;border:2px solid #5686a3!important;
  min-height:2.8rem;min-width:0;width:auto;max-width:100%;
}
.stApp [data-testid="stMain"] :is(.st-key-qe_view_clinics [data-testid="stForm"],
.st-key-qe_view_practice [data-testid="stForm"],
.st-key-qe_open_practice100,
.st-key-p100_start,
.st-key-p100_generate,
.st-key-p100_slip) button :is(p,span){
  color:#142e46!important;-webkit-text-fill-color:#142e46!important;opacity:1!important;
}
.stApp [data-testid="stMain"] :is(.st-key-qe_view_clinics [data-testid="stForm"],
.st-key-qe_view_practice [data-testid="stForm"],
.st-key-qe_open_practice100,
.st-key-p100_start,
.st-key-p100_generate,
.st-key-p100_slip) button p{
  display:block;white-space:normal;overflow:visible;text-overflow:clip;
  overflow-wrap:anywhere;line-height:1.35;font-size:1rem;font-weight:720;
}
.stApp [data-testid="stMain"] :is(.st-key-qe_view_clinics [data-testid="stForm"],
.st-key-qe_view_practice [data-testid="stForm"],
.st-key-qe_open_practice100,
.st-key-p100_start,
.st-key-p100_generate,
.st-key-p100_slip) button:hover:not(:disabled){background:#c1e7fa!important;border-color:#346883!important}
.stApp [data-testid="stMain"] :is(.st-key-qe_view_clinics [data-testid="stForm"],
.st-key-qe_view_practice [data-testid="stForm"],
.st-key-qe_open_practice100,
.st-key-p100_start,
.st-key-p100_generate,
.st-key-p100_slip) button:disabled{background:#e8eef2!important;color:#334d62!important;opacity:1!important}
.stApp [data-testid="stMain"] :is(.st-key-qe_view_clinics [data-testid="stForm"],
.st-key-qe_view_practice [data-testid="stForm"],
.st-key-qe_open_practice100,
.st-key-p100_start,
.st-key-p100_generate,
.st-key-p100_slip) button:focus-visible{outline:3px solid #193b59!important;outline-offset:3px}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    lang = st.radio("Language / زبان", ("English", "اردو"), horizontal=True, key="qe_language")
urdu = lang == "اردو"


def t(en, ur):
    return ur if urdu else en


def config(key, default=""):
    value = os.environ.get(key)
    if value is not None:
        return value
    try:
        return str(st.secrets.get(key, default))
    except FileNotFoundError:
        return default


# Streamlit can retain the imported module and cached DB objects across a deploy.
# Resolve the current implementation before constructing a fresh catalog resource.
if getattr(queue_store, "CLINIC_FLOW_VERSION", None) != 5:
    queue_store = reload(queue_store)
import hospital_tools as hub
QueueError = queue_store.QueueError
ticket = queue_store.ticket


@st.cache_resource
def get_visit_store_v5(url):
    return queue_store.QueueStore(url)


def status_text(s):
    return {
        "waiting": t("Waiting", "انتظار میں"),
        "called": t("Called", "باری آ گئی"),
        "serving": t("Being served", "سروس جاری ہے"),
        "completed": t("Completed", "مکمل"),
        "missed": t("Missed", "باری چھوٹ گئی"),
        "cancelled": t("Cancelled", "منسوخ"),
    }[s]


def show_error(exc):
    msgs = {
        'fields':t('Check all names and fields. Use letters, spaces, digits, periods or hyphens.','تمام خانے درست کریں۔'),
        'pending':t('Your application is under review.','درخواست زیر غور ہے۔'),
        'already_exists':t('This counter already exists.','یہ کاؤنٹر پہلے سے موجود ہے۔'),
        'duplicate':t('You already have an active token.','آپ کا ٹوکن موجود ہے۔'),
        'invalid_code':t('Check the code for the called token.','ٹوکن کا کوڈ چیک کریں۔'),
        'expired':t('This time has passed. Choose another slot.','وقت گزر گیا۔ نیا وقت چنیں۔'),
        'taken':t('This slot was just booked. Please choose another.','یہ وقت بک ہو گیا ہے۔ دوسرا وقت منتخب کریں۔'),
        "queue_full": t("The queue is full. Please try later.", "قطار بھر گئی ہے۔ دوبارہ کوشش کریں۔"),
        "counter_busy": t("Finish the current token before calling another.", "اگلا ٹوکن بلانے سے پہلے موجودہ ٹوکن مکمل کریں۔"),
        "empty": t("No waiting tokens yet.", "ابھی قطار میں کوئی ٹوکن نہیں ہے۔"),
        "cannot_cancel": t("Only a waiting token can be cancelled.", "صرف زیر انتظار ٹوکن منسوخ کیا جا سکتا ہے۔"),
        "invalid_transition": t("This token has already changed. Refresh and try again.", "ٹوکن کی حالت بدل چکی ہے۔ صفحہ تازہ کر کے کوشش کریں۔"),
        "unknown_queue": t("That service queue is not available.", "یہ سروس قطار دستیاب نہیں ہے۔"),
        "invalid_sample_alias": t("Choose a fictional patient from the list.", "فہرست سے فرضی مریض منتخب کریں۔"),
    }
    st.error(msgs.get(str(exc), t("Queue service temporarily unavailable.", "قطار کی سروس عارضی طور پر دستیاب نہیں۔")))


def qe_heading(kicker, title, description):
    st.markdown(
        f'<section class="qe-surface-head" dir="{"rtl" if urdu else "ltr"}">'
        f'<div class="qe-kicker">{escape(kicker)}</div><h2>{escape(title)}</h2>'
        f'<p>{escape(description)}</p></section>', unsafe_allow_html=True,
    )


steps = (
    t("Join the queue", "قطار میں شامل ہوں"),
    t("Track your position", "اپنی باری دیکھیں"),
    t("Go to the counter when called", "بلانے پر کاؤنٹر پر جائیں"),
)
journey = "".join(
    f'<div class="qe-journey-row"><span class="qe-step" aria-hidden="true">{i:02}</span>'
    f'<span>{escape(label)}</span></div>' for i, label in enumerate(steps, 1)
)
def show_landing_hero():
    st.markdown(
        f'<section class="qe-hero" dir="{"rtl" if urdu else "ltr"}"><div>'
        f'<div class="kicker">{t("DIGITAL SERVICE QUEUE · DEMO", "ڈیجیٹل قطار · نمونہ")}</div>'
        f'<h1>QueueEase</h1><p>{t("Wait virtually. Go to the counter when it’s your turn.", "دور سے اپنی باری دیکھیں اور وقت پر کاؤنٹر پر جائیں۔")}</p></div>'
        f'<div class="qe-journey">{journey}</div></section>', unsafe_allow_html=True,
    )

db = config("QUEUEEASE_DATABASE_URL")
if not db:
    db = "sqlite:///" + str(Path(__file__).resolve().with_name("queueease.sqlite3"))
try:
    store = get_visit_store_v5(db)
    catalog = store.catalog()
    account=store.account(st.session_state.get("passkey"))
    for q in catalog:store.admit(q["id"])
    if account:
        own_code=store.current(account["id"])
        if own_code:st.session_state.current_code=own_code
except (SQLAlchemyError, ValueError):
    st.error(t("The queue database is unavailable.", "قطار کا ڈیٹا بیس دستیاب نہیں۔"))
    st.stop()

PAGES = {
    "landing": ("Welcome", "خوش آمدید", ":material/home:"),
    "visitor": ("Visitor dashboard", "وزیٹر ڈیش بورڈ", ":material/dashboard:"),
    "ticket": ("My token", "میرا ٹوکن", ":material/confirmation_number:"),
    "board": ("Live queue board", "قطار کا لائیو بورڈ", ":material/monitor:"),
    "clinics": ("Hospital map", "ہسپتال کا نقشہ", ":material/location_on:"),
    "practice": ("Practice clinic", "پریکٹس کلینک", ":material/science:"),
    "practice100": ("100-patient practice", "۱۰۰ مریضوں کی مشق", ":material/groups:"),
    "appointments": ("Appointments", "ملاقاتیں", ":material/calendar_month:"),
    "notifications": ("Notifications", "اطلاعات", ":material/notifications:"),
    "profile": ("My profile", "میری پروفائل", ":material/person:"),
    "signin": ("Patient sign-in", "مریض کا سائن اِن", ":material/person:"),
    "access": ("Sign in", "سائن اِن", ":material/login:"),
    "staff_signin": ("Clinic staff sign-in", "کلینک اسٹاف سائن اِن", ":material/support_agent:"),
    "register": ("Create account", "اکاؤنٹ بنائیں", ":material/person_add:"),
    "staff": ("Staff counter", "عملے کا کاؤنٹر", ":material/support_agent:"),
    "admin": ("Administration", "انتظامیہ", ":material/admin_panel_settings:"),
    "compare": ("Compare hospitals", "ہسپتالوں کا موازنہ", ":material/compare_arrows:"),
    "hospitals": ("Register hospital", "ہسپتال رجسٹر کریں", ":material/local_hospital:"),
    "booking": ("Book appointment", "ملاقات کا وقت لیں", ":material/event_available:"),
}
BRAND = '''<svg viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="11" fill="#00796e"/>
<circle cx="17" cy="17" r="9" stroke="white" fill="none" stroke-width="4"/>
<path d="M20 20l8 8" stroke="#91f6d1" stroke-width="4" stroke-linecap="round"/></svg>'''


def label(page):
    return t(*PAGES[page][:2])


def staff_session_unlocked():
    return (st.session_state.get("qe_workspace") == "staff"
            and st.session_state.get("staff_unlocked", False)
            and len(config("QUEUEEASE_STAFF_PIN")) >= 12)


def go(page):
    if page in ("staff", "admin", "staff_signin") and st.session_state.get("qe_workspace") != "staff":
        return
    if page == "admin" and not staff_session_unlocked():
        return
    st.session_state.qe_page = page


def choose_workspace(role):
    st.session_state.staff_unlocked = False
    st.session_state.pop("staff_receipt", None)
    st.session_state.qe_workspace = role
    go("staff_signin" if role == "staff" else "visitor")


def open_patient_signin():
    choose_workspace("visitor")
    go("signin")


def nav_button(page):
    st.button(label(page), icon=PAGES[page][2], on_click=go, args=(page,),
              key=f"qe_nav_{page}", use_container_width=True,
              type="primary" if st.session_state.get("qe_page", "landing") == page else "secondary")


with st.sidebar:
    st.markdown(f'<div class="qe-brand">{BRAND}<span>QueueEase</span></div>', unsafe_allow_html=True)
    workspace = st.session_state.get("qe_workspace", "visitor")
    if workspace == "staff":
        staff_pages = ("landing", "staff_signin", "staff", "board", "practice")
        if staff_session_unlocked():
            staff_pages += ("admin",)
        groups = ((t("CLINIC STAFF", "کلینک کا عملہ"), staff_pages),)
    else:
        groups = (
            (t("PATIENT & VISITOR", "مریض اور وزیٹر"), ("landing", "visitor", "ticket", "clinics", "board", "practice")),
            (t("PLAN A VISIT", "دورے کی منصوبہ بندی"), ("compare", "appointments", "notifications", "profile", "hospitals")),
            (t("ACCOUNT", "اکاؤنٹ"), (() if account else ("access", "register"))),
        )
    for index, (title, pages) in enumerate(groups):
        if not pages:continue
        st.markdown(f'<div class="qe-nav-caption">{escape(title)}</div>', unsafe_allow_html=True)
        for item in pages:
            nav_button(item)
        if index == 0 and workspace != "staff":
            with st.expander(t("Staff access", "عملے کے لیے رسائی"), expanded=False):
                st.caption(t("Clinic staff only. The counter requires a staff passphrase.",
                             "صرف کلینک کے عملے کے لیے۔ کاؤنٹر کے لیے اسٹاف پاس فریز درکار ہے۔"))
                st.button(t("I’m clinic staff", "میں کلینک کا عملہ ہوں"), icon=":material/support_agent:",
                          key="qe_sidebar_choose_staff", on_click=choose_workspace, args=("staff",),
                          use_container_width=True)


    if workspace=='staff':
        st.button(t("Back to visitor","وزیٹر پر واپس"),on_click=choose_workspace,args=("visitor",))
    if account:
        if st.button(t('Sign out','لاگ آؤٹ')):
            st.session_state.clear()
            st.rerun()


def panel(title, desc, preview=False):
    badge = f'<span class="qe-preview-tag">{t("Design preview", "ڈیزائن کا نمونہ")}</span>' if preview else ""
    st.markdown(
        f'<section class="qe-panel" dir="{"rtl" if urdu else "ltr"}">{badge}'
        f'<h3>{escape(title)}</h3><p>{escape(desc)}</p></section>', unsafe_allow_html=True,
    )


def jump(page, caption=None, key=None, primary=False):
    st.button(caption or label(page), on_click=go, args=(page,), icon=PAGES[page][2],
              key=key or f"qe_jump_{page}", type="primary" if primary else "secondary")


CATALOG_UR = {
    "QueueEase Demo Center": "کیو ایز نمونہ سینٹر",
    "Main Branch": "مرکزی برانچ",
    "East Branch": "مشرقی برانچ",
    "General enquiries": "عمومی معلومات",
    "Document collection": "دستاویزات کی وصولی",
    "Student services": "طلبہ کی خدمات",
    "Counter 1": "کاؤنٹر ۱",
    "Counter 2": "کاؤنٹر ۲",
}


def catalog_label(value):
    names = {
        "QueueEase Demo Center": ("QueueEase Sample Clinic", "کیو ایز فرضی کلینک"),
        "General enquiries": ("General consultation", "عمومی معائنہ"),
        "Document collection": ("Follow-up visit", "دوبارہ معائنہ"),
        "Student services": ("Wellness consultation", "صحت سے متعلق مشاورت"),
    }
    if value in names:
        return t(*names[value])
    return CATALOG_UR.get(value, value) if urdu else value


def doctor_title(queue):
    return queue.get("doctor") or t("Doctor not assigned", "ڈاکٹر مقرر نہیں")


def queue_picker(scope):
    def site(q):
        return (q["organization"], q["branch"])
    branches = list(dict.fromkeys(map(site, catalog)))
    choice = st.session_state.pop("recommended", None) if scope == "visitor" else None
    if choice:
        chosen = next((q for q in catalog if q["id"] == choice[0]), None)
        if chosen:
            st.session_state[f"{scope}_branch"] = site(chosen)
            st.session_state[f"{scope}_service_{branches.index(site(chosen))}"] = choice[0]
            st.session_state.travel = choice[1]
            st.session_state.trip_choice = choice
    col_a, col_b = st.columns(2)
    branch = col_a.selectbox(t("Branch", "برانچ"), branches,
        format_func=lambda b: " · ".join(map(catalog_label,b)), key=f"{scope}_branch")
    records = {q["id"]: q for q in catalog if site(q) == branch}
    qid = col_b.selectbox(t("Doctor and service", "ڈاکٹر اور سروس"), list(records),
        format_func=lambda id_: f'{doctor_title(records[id_])} · {catalog_label(records[id_]["service"])}',
        key=f"{scope}_service_{branches.index(branch)}")
    return records[qid]


def location_card(queue=None):
    q = queue or catalog[0]
    fields = ("branch", "service", "counter")
    detail = " · ".join([escape(doctor_title(q)), *(escape(catalog_label(q[k])) for k in fields)])
    st.markdown(
        f'<div class="qe-location" dir="{"rtl" if urdu else "ltr"}">'
        f'<strong>{escape(catalog_label(q.get("organization", catalog[0]["organization"])))}</strong>'
        f'<div>{detail}</div></div>', unsafe_allow_html=True,
    )


sound_panel = components.declare_component("qe_turn_chime",path=str(Path(__file__).resolve().parent/"queue_alert"))

def turn_alert(reference,phase,ahead,scope):
    stage="next" if phase=="waiting" and ahead==0 else phase
    sound_panel(ticket=reference,stage=stage,ur=urdu,key=f"chime_{scope}_{reference}",default=None)

@st.fragment(run_every=5)
def show_tracking(code):
    try:
        state = store.track(code)
        counts = store.doctor_counts(state["queue_id"]) if state else None
    except SQLAlchemyError:
        st.warning(t("Could not refresh; try again shortly.", "تازہ معلومات نہ مل سکیں؛ دوبارہ کوشش کریں۔"))
        return
    if not state:
        st.warning(t("Tracking code not found.", "ٹریکنگ کوڈ نہیں ملا۔"))
        return
    st.markdown(
        f'<div class="qe-ticket" dir="{"rtl" if urdu else "ltr"}"><div>'
        f'<p>{t("Digital ticket", "ڈیجیٹل ٹوکن")}</p><strong>{ticket(state["number"], state["queue_id"])}</strong></div>'
        f'<span class="qe-state">{status_text(state["state"])}</span></div>', unsafe_allow_html=True,
    )
    if state["state"] in ("waiting","called"):
        turn_alert(ticket(state["number"],state["queue_id"]),state["state"],state["ahead"],"ticket")
    if state.get("sample_alias"):
        alias = state["sample_alias"]
        st.success(t(f"Reception created this token for {alias}.", f"استقبالیہ نے یہ ٹوکن {alias} کے لیے بنایا ہے۔"))
    location_card(state)
    c1, c2, c3 = st.columns(3)
    c1.metric(t("Your token", "آپ کا ٹوکن"), ticket(state["number"], state["queue_id"]))
    c2.metric(t("Status", "حالت"), status_text(state["state"]))
    c3.metric(t("People ahead", "آپ سے پہلے"), state["ahead"] if state["ahead"] is not None else "—")
    if counts is not None:
        serving, completed, behind = st.columns(3)
        current = state["active"]
        serving.metric(t("Current token", "موجودہ ٹوکن"),
                       ticket(current, state["queue_id"]) if current is not None else "—")
        completed.metric(t("Seen today", "آج معائنہ مکمل"), counts["served_today"])
        behind.metric(t("People behind you", "آپ کے بعد"), state["behind"] if state["behind"] is not None else "—")
    if state["state"] == "waiting":
        st.caption(t(f"Estimated wait: about {state['estimate']} min. This is not a guarantee.",
                     f"اندازاً انتظار: {state['estimate']} منٹ۔ یہ وقت یقینی نہیں ہے۔"))
        if state["ahead"] == 0:
            st.info(t("You’re next in the waiting queue. Watch for your call.", "قطار میں اگلی باری آپ کی ہے۔ اعلان دیکھتے رہیں۔"))
        departure(state,code)
        if st.checkbox(t("I want to cancel this ticket","میں یہ ٹوکن منسوخ کرنا چاہتا ہوں"),key="want_cancel_"+str(state["number"])) and st.button(t("Cancel my token", "میرا ٹوکن منسوخ کریں"), key="cancel_token"):
            try:
                store.cancel(code, state["queue_id"])
                hub.notify(store,state["queue_id"],config)
                st.rerun()
            except QueueError as e:
                show_error(e)
    if state["state"] == "called":
        counter = catalog_label(state["counter"])
        st.success(t(f"It’s your turn. Please go to {counter}.", f"آپ کی باری ہے۔ {counter} پر جائیں۔"))
    st.caption(t("Last refreshed", "آخری اپ ڈیٹ") + " · " +
               datetime.now(ZoneInfo("Asia/Karachi")).strftime("%H:%M:%S PKT"))


def tracking_form(key):
    with st.form(key):
        lookup = st.text_input(t("Private tracking code", "نجی ٹریکنگ کوڈ"), max_chars=24)
        if st.form_submit_button(t("Track token", "ٹوکن دیکھیں")):
            lookup = lookup.strip().upper()
            try:
                if re.fullmatch(r"[A-F0-9]{24}", lookup) and store.track(lookup):
                    st.session_state.current_code = lookup
                    st.rerun()
                else:
                    st.warning(t("Enter the 24-character tracking code shown on your token.",
                                 "اپنے ٹوکن کا ۲۴ حروف والا ٹریکنگ کوڈ درج کریں۔"))
            except SQLAlchemyError:
                st.error(t("Could not look up the token.", "ٹوکن نہیں دیکھا جا سکا۔"))


def show_visitor():
    qe_heading(t("Visitor dashboard", "وزیٹر ڈیش بورڈ"), t("Your visit", "آپ کا دورہ"),
               t("Take a digital token or resume tracking with your private code.",
                 "ڈیجیٹل ٹوکن لیں یا اپنے نجی کوڈ سے باری دوبارہ دیکھیں۔"))
    queue = queue_picker("visitor")
    location_card(queue)
    waiting,eta,_=store.forecast(queue['id'])
    st.caption(t("Estimate source","اندازے کا ذریعہ")+" · "+hub.method(store.model_report(queue['id']),t))
    st.info(t(f"{waiting} waiting · Estimated wait {eta} min",f"{waiting} منتظر · انتظار تقریباً {eta} منٹ"))
    if not account:
        st.session_state.travel=st.number_input(t("Travel time (minutes)","سفر کے منٹ"),0,240,st.session_state.get("travel",10))
    if st.button(t("Join the queue", "قطار میں شامل ہوں"), type="primary", key="join_token"):
        try:
            old_code = st.session_state.get("current_code")
            previous = store.track(old_code) if old_code else None
            if previous and previous["state"] in ("waiting", "called", "serving"):
                st.warning(t("You already have an active token in this session.", "اس سیشن میں آپ کا ٹوکن پہلے سے موجود ہے۔"))
            else:
                st.session_state.current_code = store.issue(queue["id"],uid=account["id"] if account else None)
                choice = st.session_state.pop("trip_choice", None)
                if account and choice and choice[0] == queue["id"]:
                    st.session_state.trip_override = (st.session_state.current_code, choice[1])
                st.rerun()
        except QueueError as e:
            show_error(e)
        except SQLAlchemyError:
            st.error(t("Could not issue a token right now.", "اس وقت ٹوکن جاری نہیں ہو سکا۔"))
    with st.expander(t("Track an existing token", "موجودہ ٹوکن کی باری دیکھیں")):
        tracking_form("track_existing")
    code = st.session_state.get("current_code")
    if code:
        st.caption(t("Save this private tracking code to reopen your token on another device.",
                     "دوسرے آلے پر اپنا ٹوکن کھولنے کے لیے یہ نجی کوڈ محفوظ کریں۔"))
        st.code(code, language=None)
        show_tracking(code)
        jump("ticket", t("Open my ticket", "اپنا ٹوکن کھولیں"), key="qe_visit_ticket")


@st.fragment(run_every=5)
def show_board(queue):
    try:
        store.admit(queue["id"])
        counts = store.doctor_counts(queue["id"])
    except SQLAlchemyError:
        st.warning(t("Could not refresh the board.", "بورڈ کی معلومات تازہ نہیں ہو سکیں۔"))
        return
    a, b, c, d = st.columns(4)
    current = counts["current_token"]
    a.metric(t("Current token", "موجودہ ٹوکن"), ticket(current, queue["id"]) if current is not None else "—")
    b.metric(t("Waiting", "انتظار میں"), counts["waiting"])
    c.metric(t("With doctor", "ڈاکٹر کے پاس"), counts["with_doctor"])
    d.metric(t("Seen today", "آج معائنہ مکمل"), counts["served_today"])
    if counts.get("next_token"):
        st.info(t("Next in line · ","اگلی باری · ")+ticket(counts["next_token"], queue["id"]))
    st.caption(t("Refreshes every five seconds. The board never shows names or private codes.",
                 "ہر پانچ سیکنڈ بعد تازہ ہوتا ہے۔ یہاں نام یا نجی کوڈ ظاہر نہیں ہوتے۔"))


def show_public_display():
    qe_heading(t("Public display", "عوامی سکرین"), t("Live queue board", "قطار کا لائیو بورڈ"),
               t("See the current token and the number of people waiting.", "موجودہ ٹوکن اور انتظار کرنے والوں کی تعداد دیکھیں۔"))
    queue = queue_picker("board")
    location_card(queue)
    show_board(queue)


PRACTICE_CONTACTS = {
    "Sample Patient A": ("0000-0000001", "00000-0000001-0"),
    "Sample Patient B": ("0000-0000002", "00000-0000002-0"),
}


def practice_number(queue_id, number):
    return f"DEMO-{queue_id}-{number:03d}"


def practice_reception(doctor, queue_id):
    """A disposable simulation. No queue store, SMS provider or shared records."""
    sessions = st.session_state.setdefault("qe_practice_counters", {})
    simulation = sessions.setdefault(queue_id, {
        "tickets": [{"number": i, "alias": visit["sample_alias"], "state": visit["state"]}
                    for i, visit in enumerate(doctor["visits"], 1)],
        "notices": [],
    })
    records = simulation["tickets"]
    surveys = simulation["notices"]
    baseline = len(doctor["visits"])

    def token_number(number):
        return practice_number(queue_id, number)

    def notice(row, kind):
        # Seeded tickets lack a sample phone; an SMS is not even simulated for them.
        if row.get("phone"):
            surveys.append((row["number"], row["phone"], kind))

    def call_waiting():
        row = next((item for item in records if item["state"] == "waiting"), None)
        if row:
            row["state"] = "called"
            notice(row, "called")

    with st.expander(t("Practice Service Counter", "پریکٹس سروس کاؤنٹر"), expanded=True):
        st.caption(t("Fictional details only. Tokens and message previews stay in this session.",
                     "صرف فرضی معلومات۔ ٹوکن اور پیغام کا نمونہ اسی سیشن تک محدود ہے۔"))
        with st.form("qe_practice_reception"):
            name = st.selectbox(t("Sample patient name", "فرضی مریض کا نام"), tuple(PRACTICE_CONTACTS),
                                key="qe_practice_name")
            phone = st.selectbox(t("Sample phone", "فرضی فون نمبر"),
                                 [value[0] for value in PRACTICE_CONTACTS.values()], key="qe_practice_phone")
            cnic = st.selectbox(t("Sample CNIC", "فرضی شناختی کارڈ نمبر"),
                                [value[1] for value in PRACTICE_CONTACTS.values()], key="qe_practice_cnic")
            submit = st.form_submit_button(t("Generate practice token", "پریکٹس ٹوکن بنائیں"), type="primary")
        matched = PRACTICE_CONTACTS[name] == (phone, cnic)
        if submit:
            if not matched:
                st.warning(t("Choose matching sample details. No token was created.",
                             "ایک ہی فرضی مریض کی تفصیلات منتخب کریں۔ کوئی ٹوکن نہیں بنا۔"))
            elif len(records) - baseline >= 20:
                st.info(t("You’ve reached 20 practice tokens for this doctor in this session.",
                          "اس سیشن میں اس ڈاکٹر کے ۲۰ پریکٹس ٹوکن بن چکے ہیں۔"))
            else:
                records.append(dict(number=len(records) + 1, alias=name, phone=phone, cnic=cnic, state="waiting"))
        if len(records) > baseline and (not submit or matched):
            number = token_number(records[-1]["number"])
            st.success(t(f"Latest practice token: {number}", f"تازہ پریکٹس ٹوکن: {number}"))
            from practice_hundred_view import minimal_practice_slip
            latest = records[-1]
            slip = minimal_practice_slip(t, number, latest["alias"],
                                         f"PAT-{queue_id}-{latest['number']:03d}", latest["phone"])
            st.download_button(t("Download practice slip", "پریکٹس پرچی ڈاؤن لوڈ کریں"),
                               slip, f"queueease-{number}.html", mime="text/html",
                               key="qe_practice_print", on_click="ignore")

        st.markdown("**" + t("Manage the practice queue", "پریکٹس قطار چلائیں") + "**")
        active = next((item for item in records if item["state"] in ("called", "serving")), None)
        auto = st.toggle(t("Auto-call next", "اگلی باری خودکار بلائیں"),
                         key=f"practice_auto_{queue_id}")
        if active is None:
            if st.button(t("Call next", "اگلی باری بلائیں"), key="qe_practice_call",
                         disabled=not any(r["state"] == "waiting" for r in records)):
                call_waiting()
                st.rerun()
        elif active["state"] == "called":
            first, second = st.columns(2)
            if first.button(t("Start service", "معائنہ شروع کریں"), key="qe_practice_start"):
                active["state"] = "serving"
                st.rerun()
            if second.button(t("Mark missed & call next", "باری رہ گئی، اگلا مریض بلائیں"),
                             key="qe_practice_miss"):
                active["state"] = "missed"
                notice(active, "missed")
                call_waiting()
                st.rerun()
        else:
            caption = (t("Complete & call next", "معائنہ مکمل کریں اور اگلی باری بلائیں")
                       if auto else t("Complete service", "معائنہ مکمل کریں"))
            if st.button(caption, key="qe_practice_complete"):
                active["state"] = "completed"
                if auto:
                    call_waiting()
                st.rerun()

    with st.expander(t("Practice register", "پریکٹس رجسٹر")):
        st.caption(t("Per doctor, in this session only. The printable copy excludes contact details.",
                     "ہر ڈاکٹر کا رجسٹر صرف اسی سیشن میں ہے۔ پرنٹ میں فون اور شناختی نمبر نہیں۔"))
        if records:
            columns = (t("Token", "ٹوکن"), t("Sample patient", "فرضی مریض"), t("Status", "حالت"))
            rows = [(token_number(r["number"]), r["alias"], status_text(r["state"])) for r in records]
            st.table([dict(zip(columns, row)) | {t("Sample phone", "فرضی فون"): r.get("phone", "—"),
                                               t("Sample CNIC", "فرضی شناختی نمبر"): r.get("cnic", "—")}
                      for row, r in zip(rows, records)])
            report = printable_page(
                t("QueueEase · Practice register", "کیو ایز · پریکٹس رجسٹر"),
                [(t("Doctor", "ڈاکٹر"), doctor_title(doctor))], rows, columns=columns,
                note=t("Fictional records only.", "صرف فرضی ریکارڈ۔"))
            st.download_button(t("Download practice register", "پریکٹس رجسٹر ڈاؤن لوڈ کریں"),
                               report, f"queueease-practice-register-{queue_id}.html",
                               mime="text/html", key="qe_practice_print_register", on_click="ignore")
        else:
            st.caption(t("No practice tokens yet.", "ابھی کوئی پریکٹس ٹوکن نہیں۔"))

    with st.expander(t("Simulated message log", "فرضی پیغامات کا ریکارڈ")):
        st.caption(t("Preview only. No SMS has been sent.", "صرف نمونہ۔ کوئی SMS نہیں بھیجا گیا۔"))
        copy = {"called": t("It’s your turn. Please come to reception.", "آپ کی باری ہے۔ استقبالیہ پر آئیں۔"),
                "missed": t("You missed your turn. Contact reception.", "آپ کی باری رہ گئی۔ استقبالیہ سے رابطہ کریں۔")}
        if surveys:
            st.table([{t("Token", "ٹوکن"): token_number(number), t("Sample recipient", "فرضی وصول کنندہ"): phone,
                       t("Message preview", "پیغام کا نمونہ"): copy[kind]}
                      for number, phone, kind in reversed(surveys)])
        else:
            st.caption(t("No messages yet. Call a token that you registered above to see a preview.",
                         "ابھی کوئی پیغام نہیں۔ نمونہ دیکھنے کے لیے اوپر بنایا ہوا ٹوکن بلائیں۔"))
    return records


def show_practice_clinic():
    qe_heading(t("Sample data", "نمونہ ڈیٹا"), label("practice"),
               t("Explore a fictional clinic day and see how a visitor's position is displayed.",
                 "فرضی کلینک کا ایک دن دیکھیں اور سمجھیں کہ وزیٹر کو اپنی باری کیسے نظر آتی ہے۔"))
    st.info(t("Practice only. These sample tokens are separate from the live queue.",
              "یہ صرف مشق ہے۔ یہ نمونہ ٹوکن اصل قطار سے الگ ہیں۔"))
    st.button(t("Practice Service Counter · 100 patients", "پریکٹس سروس کاؤنٹر · ۱۰۰ مریض"),
              icon=PAGES["practice100"][2], type="primary",
              key="qe_open_practice100", on_click=go, args=("practice100",), use_container_width=True)
    fixture = Path(__file__).resolve().parent / "tests" / "fixtures" / "fictional_clinic_day.json"
    try:
        queues = json.loads(fixture.read_text(encoding="utf-8"))["queues"]
    except (OSError, ValueError, KeyError):
        st.warning(t("Practice data could not be loaded.", "پریکٹس ڈیٹا دستیاب نہیں۔"))
        return
    by_id = {item["queue_id"]: item for item in queues}
    selected = st.selectbox(
        t("Sample doctor", "نمونہ ڈاکٹر"), list(by_id), key="qe_practice_doctor",
        format_func=lambda qid: f"{doctor_title(by_id[qid])} · {catalog_label(by_id[qid]['branch'])}",
    )
    records = practice_reception(by_id[selected], selected)

    def sample_token(position):
        return practice_number(selected, position)

    waiting = [r["number"] for r in records if r["state"] == "waiting"]
    active = next((r["number"] for r in records if r["state"] in ("called", "serving")), None)
    completed = sum(r["state"] == "completed" for r in records)
    serving = sum(r["state"] == "serving" for r in records)
    a, b, c, d = st.columns(4)
    a.metric(t("Current token", "موجودہ ٹوکن"), sample_token(active) if active else "—")
    b.metric(t("Waiting", "انتظار میں"), len(waiting))
    c.metric(t("With doctor", "ڈاکٹر کے پاس"), serving)
    d.metric(t("Seen today", "آج معائنہ مکمل"), completed)
    if records:
        st.subheader(t("Try visitor tracking", "وزیٹر ٹریکنگ آزمائیں"))
        positions = {r["number"]: r["state"] for r in records}
        tracking_key = f"practice_follow_{selected}"
        if st.session_state.get(tracking_key) not in positions:
            st.session_state[tracking_key] = waiting[0] if waiting else active or records[-1]["number"]
        chosen = st.selectbox(t("Token to track", "ٹریک کرنے کے لیے ٹوکن"), list(positions),
                              key=tracking_key, format_func=sample_token)
        status = positions[chosen]
        st.caption(t("Status", "حالت") + ": " + status_text(status))
        if status == "waiting":
            ahead = waiting.index(chosen)
            turn_alert(sample_token(chosen), status, ahead, "practice")
            if ahead == 0:
                st.info(t("You’re next in the waiting queue. Watch for your call.",
                          "قطار میں اگلی باری آپ کی ہے۔ اعلان دیکھتے رہیں۔"))
            left, right = st.columns(2)
            left.metric(t("People ahead", "آپ سے آگے"), ahead)
            right.metric(t("People behind you", "آپ کے پیچھے"), len(waiting) - ahead - 1)

        elif status == "called":
            turn_alert(sample_token(chosen), status, None, "practice")
            st.success(t(f"It’s your turn. {sample_token(chosen)} has been called.",
                         f"آپ کی باری ہے۔ {sample_token(chosen)} کو بلا لیا گیا ہے۔"))


def unlock():
    configured = config("QUEUEEASE_STAFF_PIN")
    if len(configured) < 12:
        st.info(t("Staff controls are locked until a staff passphrase is configured.",
                  "عملے کا پاس فریز ترتیب دینے تک کاؤنٹر بند ہے۔"))
        return False
    if st.session_state.get("staff_unlocked"):
        if st.button(t("Lock staff counter", "کاؤنٹر بند کریں"), key="staff_lock"):
            st.session_state.staff_unlocked = False
            st.session_state.pop("staff_receipt", None)
            st.rerun()
        return True
    with st.form("staff_login", clear_on_submit=True):
        pin = st.text_input(t("Staff passphrase", "عملے کا پاس فریز"), type="password", max_chars=160)
        if st.form_submit_button(t("Unlock staff counter", "کاؤنٹر کھولیں")):
            now_time = time.monotonic()
            if now_time < st.session_state.get("staff_retry_after", 0):
                st.warning(t("Wait a few seconds and try again.", "چند سیکنڈ بعد دوبارہ کوشش کریں۔"))
            elif secrets.compare_digest(pin.encode(), configured.encode()):
                st.session_state.staff_unlocked = True
                st.rerun()
            else:
                st.session_state.staff_retry_after = now_time + 5
                st.error(t("Passphrase not accepted.", "پاس فریز درست نہیں۔"))
    return False


def staff_action(fn, *args):
    try:
        fn(*args)
        hub.notify(store,args[0] if len(args)==1 else args[2],config)
        st.rerun()
    except QueueError as e:
        show_error(e)
    except SQLAlchemyError:
        st.error(t("The queue could not be updated.", "قطار کی حالت تبدیل نہیں ہو سکی۔"))


def printable_page(title, heading, rows, *, columns=None, note=""):
    def cell(value):
        return escape(str(value))

    meta = "".join(f"<dt>{cell(k)}</dt><dd>{cell(v)}</dd>" for k, v in heading)
    if columns:
        labels = "".join(f'<th scope="col">{cell(label)}</th>' for label in columns)
        body = "".join("<tr>" + "".join(f"<td>{cell(v)}</td>" for v in row) + "</tr>" for row in rows)
        content = f"<table><thead><tr>{labels}</tr></thead><tbody>{body}</tbody></table>"
    else:
        content = "<dl>" + "".join(f"<dt>{cell(k)}</dt><dd>{cell(v)}</dd>" for k, v in rows) + "</dl>"
    return (
        f'<!doctype html><html lang="{"ur" if urdu else "en"}" dir="{"rtl" if urdu else "ltr"}">'
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{cell(title)}</title><style>'
        'body{font:16px system-ui,sans-serif;color:#102a2a;max-width:52rem;margin:2rem auto;padding:0 1rem}'
        'h1{font-size:1.8rem} dt{font-weight:650} dd{margin:0 0 .8rem;overflow-wrap:anywhere}'
        'table{border-collapse:collapse;width:100%} th,td{text-align:start;padding:.45rem;border:1px solid #758582}'
        'thead{display:table-header-group} tr{break-inside:avoid} .print-hint{color:#47635f}'
        '@media print{body{margin:0;padding:0;color:#000}.print-hint{display:none}}'
        f'</style><h1>{cell(title)}</h1><dl>{meta}</dl>{content}<p>{cell(note)}</p>'
        f'<p class="print-hint">{cell(t("Press Ctrl+P or use your browser’s Print menu.",
                                        "پرنٹ کے لیے Ctrl+P دبائیں یا براؤزر کا پرنٹ مینو استعمال کریں۔"))}</p></html>'
    )


def reception_heading(queue):
    return [(t("Clinic", "کلینک"), catalog_label(queue["organization"])),
            (t("Branch", "برانچ"), catalog_label(queue["branch"])),
            (t("Doctor", "ڈاکٹر"), doctor_title(queue))]


def show_staff_register(queue):
    with st.expander(t("Today's reception register", "آج کا استقبالیہ رجسٹر")):
        st.caption(t("Staff only. Sample reception visits for the selected doctor; no private codes.",
                     "صرف عملے کے لیے۔ منتخب ڈاکٹر کے فرضی استقبالیہ ٹوکن، بغیر نجی کوڈ کے۔"))
        try:
            records = store.reception_register(queue["id"])
        except SQLAlchemyError:
            st.warning(t("Could not load the reception register.", "استقبالیہ رجسٹر دستیاب نہیں۔"))
            return
        tz = ZoneInfo("Asia/Karachi")
        day = datetime.now(tz).date().isoformat()
        columns = [t("Token", "ٹوکن"), t("Sample patient", "فرضی مریض"),
                   t("Status", "حالت"), t("Issued (PKT)", "اجرا (پاکستانی وقت)")]
        rows = []
        for row in records:
            stamp = row["created_at"]
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            rows.append((ticket(row["number"], queue["id"]), row["sample_alias"], status_text(row["state"]),
                         stamp.astimezone(tz).strftime("%H:%M")))
        if not rows:
            st.info(t("No reception tokens for this doctor today.", "آج اس ڈاکٹر کا کوئی استقبالیہ ٹوکن نہیں۔"))
        else:
            st.table([dict(zip(columns, row)) for row in rows])
            title = t("QueueEase · Reception register", "کیو ایز · استقبالیہ رجسٹر")
            report = printable_page(title, reception_heading(queue) + [(t("Date (PKT)", "تاریخ"), day)],
                                    rows, columns=columns,
                                    note=t("Staff copy. Fictional patients only.", "عملے کی نقل۔ صرف فرضی مریض۔"))
            st.download_button(t("Download printable register", "پرنٹ کے لیے رجسٹر ڈاؤن لوڈ کریں"),
                               report, f"queueease-register-{queue['id']}-{day}.html",
                               mime="text/html", key="qe_print_register", on_click="ignore")


def show_staff():
    if st.session_state.pop("alert_failure",False):
        st.warning(t("Queue updated. Check alert status.","قطار اپ ڈیٹ ہوئی۔ اطلاع چیک کریں۔"))
    qe_heading(t("Staff workspace", "عملے کے لیے"), t("Service counter", "سروس کاؤنٹر"),
               t("Call the next person, start service, and close the ticket when done.",
                 "اگلی باری بلائیں، سروس شروع کریں اور مکمل ہونے پر ٹوکن بند کریں۔"))
    if st.session_state.get("qe_workspace") != "staff":
        return
    if unlock():
        queue = queue_picker("staff")
        jump('admin',key='counter_admin')
        location_card(queue)
        with st.form("staff_issue_form"):
            st.markdown("**" + t("Issue a reception token", "استقبالیہ سے ٹوکن جاری کریں") + "**")
            alias = st.selectbox(t("Sample patient", "فرضی مریض"), queue_store.SAMPLE_ALIASES, index=None,
                placeholder=t("Choose a fictional patient", "فرضی مریض منتخب کریں"), key="staff_sample_patient")
            made = st.form_submit_button(t("Generate visitor token", "وزیٹر ٹوکن بنائیں"), type="primary")
            if made:
                if not alias:
                    st.warning(t("Choose a sample patient first.", "پہلے ایک فرضی مریض منتخب کریں۔"))
                else:
                    try:
                        code = store.issue(queue["id"], sample_alias=alias)
                        st.session_state.staff_receipt = (queue["id"], code)
                    except QueueError as err:
                        show_error(err)
                    except SQLAlchemyError:
                        st.error(t("The reception token could not be created.", "استقبالیہ ٹوکن نہیں بن سکا۔"))
        receipt = st.session_state.get("staff_receipt")
        if receipt and receipt[0] == queue["id"]:
            try:
                details = store.track(receipt[1])
            except SQLAlchemyError:
                details = None
            if details:
                number = ticket(details["number"], queue["id"])
                st.success(t(f"Created {number} for {details['sample_alias']}.",
                             f"{details['sample_alias']} کے لیے {number} بنا دیا گیا۔"))
                st.caption(t("Give this private code only to the visitor. They can enter it in Track an existing token.",
                             "یہ نجی کوڈ صرف وزیٹر کو دیں۔ وہ موجودہ ٹوکن کی باری دیکھنے والے حصے میں درج کرے۔"))
                st.code(receipt[1], language=None)
                slip = printable_page(
                    t("QueueEase · Visitor token", "کیو ایز · وزیٹر ٹوکن"), reception_heading(queue),
                    [(t("Token", "ٹوکن"), number),
                     (t("Private tracking code", "نجی ٹریکنگ کوڈ"), receipt[1])],
                    note=t("Open My token in QueueEase and enter this code. Keep the slip private.",
                           "کیو ایز میں میرا ٹوکن کھول کر یہ کوڈ درج کریں۔ پرچی اپنے پاس رکھیں۔"),
                )
                st.download_button(t("Download printable token slip", "پرنٹ کے لیے ٹوکن پرچی ڈاؤن لوڈ کریں"),
                                   slip, f"queueease-{number}.html", mime="text/html",
                                   key="qe_print_slip", on_click="ignore")
        try:
            active, waiting = store.board(queue["id"])
        except SQLAlchemyError:
            st.error(t("The counter cannot load the queue.", "کاؤنٹر قطار نہیں کھول سکا۔"))
            st.stop()
        auto=st.toggle(t("Auto-call next","اگلی باری خودکار بلائیں"),key=f"auto_for_{queue['id']}",
            help=t("After completion or a missed turn, call the next waiting token at this counter. Check-in is still required.",
                   "معائنہ مکمل ہونے یا باری چھوٹنے پر اسی کاؤنٹر کا اگلا ٹوکن بلائیں۔ تصدیق پھر بھی ضروری ہے۔"))
        a,b=st.columns(2)
        a.metric(t("Waiting", "انتظار میں"), len(waiting))
        b.metric(t("Next token","اگلا ٹوکن"),ticket(waiting[0]['number'],queue['id']) if waiting else '—')
        if active:
            st.markdown(
                f'<div class="qe-ticket" dir="{"rtl" if urdu else "ltr"}"><div>'
                f'<p>{t("Current token", "موجودہ ٹوکن")}</p><strong>{ticket(active["number"], queue["id"])}</strong></div>'
                f'<span class="qe-state">{status_text(active["state"])}</span></div>',
                unsafe_allow_html=True,
            )
            if active["state"] == "called":
                with st.form(f"verify_{active['id']}",clear_on_submit=True):
                    proof=st.text_input(t("Scan QR with a keyboard scanner or enter private ticket code","سکینر سے کیو آر یا ٹوکن کا نجی کوڈ درج کریں"),type="password")
                    if st.form_submit_button(t("Verify and start service","تصدیق کریں اور سروس شروع کریں"),type="primary"):
                        staff_action(store.verify_start,active["id"],proof,queue["id"])
                if st.button(t("Missed & call next","غیر حاضر اور اگلی باری") if auto else t("Mark missed", "باری چھوٹ گئی"), key="mark_missed"):
                    staff_action(store.change_active, active["id"], "missed", queue["id"], auto)
            elif st.button(t("Complete & call next","معائنہ مکمل کریں اور اگلی باری بلائیں") if auto else t("Complete service", "سروس مکمل کریں"), type="primary", key="complete_service"):
                staff_action(store.change_active, active["id"], "completed", queue["id"], auto)
        elif st.button(t("Call next token", "اگلا ٹوکن بلائیں"), type="primary", key="call_next", disabled=not waiting):
            staff_action(store.call_next, queue["id"])
        if st.button(t("Refresh counter", "کاؤنٹر تازہ کریں"), key="staff_refresh"):
            st.rerun()
        if waiting:
            st.write(t("Next in line", "اگلی باریاں") + ": " +
                     " · ".join(ticket(r["number"], queue["id"]) for r in waiting[:8]))
        show_staff_register(queue)


def show_ticket_page():
    qe_heading(t("Visitor workspace", "وزیٹر کے لیے"), t("My token", "میرا ٹوکن"),
               t("Keep this ticket handy until your visit ends.", "اپنا دورہ مکمل ہونے تک یہ ٹوکن پاس رکھیں۔"))
    code = st.session_state.get("current_code")
    if not code:
        panel(t("No token in this session", "اس سیشن میں ٹوکن نہیں ہے"),
              t("Join the queue or recover a token with your private tracking code.",
                "قطار میں شامل ہوں یا اپنے نجی کوڈ سے پچھلا ٹوکن کھولیں۔"))
        tracking_form("qe_my_token_lookup")
        jump("visitor")
        return
    left, right = st.columns([1.7, 1])
    with left:
        show_tracking(code)
    with right:
        st.caption(t("Private tracking code", "نجی ٹریکنگ کوڈ"))
        st.code(code, language=None)
        import io,qrcode
        buffer=io.BytesIO()
        qrcode.make(code).save(buffer,format='PNG')
        st.image(buffer.getvalue(),width=185,caption=t('Private QR • Show only at check-in','نجی کیو آر • صرف کاؤنٹر پر دکھائیں'))
        st.download_button(t('Save QR','کیو آر محفوظ کریں'),buffer.getvalue(),file_name='QueueEase-QR.png',mime='image/png')
        hub.whatsapp(store,code,t,config)


def enter_account(secret):
    if not store.account(secret):
        st.error(t("Check your private sign-in key.","نجی کلید درست کریں۔"))
        return
    st.session_state.passkey=secret
    st.session_state.pop("current_code",None)
    go("profile")
    st.rerun()

@st.fragment(run_every=5)
def notices(uid):
    try:
        for q in catalog:store.admit(q["id"])
        code=store.current(uid)
        if code:
            state=store.track(code)
            if state:
                current=ticket(state['number'],state['queue_id'])
                turn_alert(current,state['state'],state['ahead'],'inbox')
                if state['state']=='waiting':departure(state,code)
                elif state['state']=='called':st.success(t("It’s your turn. Go to ","آپ کی باری ہے۔ جائیں ")+catalog_label(state['counter']))
            jump('ticket',key='notice_ticket')
        entries=store.notices(uid)
        if not entries:st.info(t('No updates yet.','ابھی کوئی اطلاع نہیں۔'))
        kinds={'next':t('You’re next','اگلی باری آپ کی ہے'),'booked':t('Appointment reserved','وقت بک ہو گیا'),'removed':t('Appointment cancelled','ملاقات منسوخ'),'expired':t('Booking expired','وقت گزر گیا')}
        for row in entries:
            stamp=row['at']
            if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=timezone.utc)
            msg=kinds[row['kind']] if row['kind'] in kinds else status_text(row['kind'])
            st.write(msg+' · '+row['ref'])
            st.caption(stamp.astimezone(queue_store.PK).strftime('%d %b %Y · %H:%M PKT'))
    except SQLAlchemyError:st.warning(t('Reconnect to see updates.','دوبارہ کوشش کریں۔'))

def departure(state,code):
    if account and not account['reminders']:return
    travel=account['travel'] if account else st.session_state.get('travel',10)
    override=st.session_state.get("trip_override")
    if override and override[0]==code:travel=override[1]
    delay=state['estimate']-travel-5
    msg=t(f'Leave in about {delay} minutes.',f'تقریباً {delay} منٹ بعد نکلیں۔') if delay>0 else t('If you are off site, leave now.','اگر آپ ابھی تک نہیں پہنچے تو اب نکلیں۔')
    st.info(msg+' '+t(f'Travel {travel} min + 5 min buffer.',f'سفر {travel} منٹ اور ۵ منٹ اضافی۔'))

def show_workspace(page):
    if page=='compare':
        hub.compare(store,catalog,t,catalog_label,doctor_title,go,account)
        return
    st.subheader(label(page))
    if page=='admin':
        if not staff_session_unlocked():return
        hub.review(store,t,catalog_label)
        q=queue_picker('admin')
        location_card(q)
        show_board(q)
        hub.analytics(store,q['id'],t)
        default=store.forecast(q['id'])[2]
        m=st.number_input(t("Default minutes per visit","فی مریض متوقع منٹ"),1,120,default,key=f"avg_{q['id']}")
        st.caption(t('After five valid visits the median is available. Regression is used only when more accurate in validation.','پانچ معائنوں کے بعد حالیہ دورانیے کا درمیانی وقت استعمال ہوگا۔'))
        if st.button(t('Save duration','دورانیہ محفوظ کریں'),type='primary'):
            store.set_minutes(q['id'],m)
            st.success(t('Saved','محفوظ ہو گیا'))
        return
    if not account:
        if page=='register':
            st.write(t('Create a demo account without a name, phone or email. Save the private key to sign in again.','نام یا فون کے بغیر ڈیمو اکاؤنٹ بنائیں۔ دوبارہ لاگ ان کے لیے کلید سنبھالیں۔'))
            if st.button(t('Generate my sign-in key','نجی کلید بنائیں'),type='primary'):
                secret=store.new_pass()
                st.session_state.fresh=True
                enter_account(secret)
            jump('signin')
        elif page=='signin':
            st.caption(t('Use your private sign-in key. Phone sign-in is not enabled.', 'نجی کلید استعمال کریں۔ فون سے سائن اِن ابھی فعال نہیں۔'))
            with st.form('signin_form',clear_on_submit=True):
                secret=st.text_input(t('Private sign-in key','نجی کلید'),type='password',max_chars=40)
                if st.form_submit_button(label('signin')):enter_account(secret.strip().upper())
            jump('register')
        else:
            st.info(t('Sign in or create a free demo account. Guest tokens work without an account.','لاگ ان کریں یا مفت ڈیمو اکاؤنٹ بنائیں۔ مہمان ٹوکن بغیر اکاؤنٹ دستیاب ہے۔'))
            jump('signin',primary=True);jump('register')
            if page=='notifications':jump('ticket')
        return
    uid=account['id']
    if page=='hospitals':
        hub.registration(store,uid,t,catalog_label)
        return
    if page=='notifications':
        st.caption(t('Keep this screen open for reminders. See My token for WhatsApp availability.','صرف ایپ میں اطلاعات۔ یاد دہانی کے لیے یہ سکرین کھلی رکھیں۔'))
        notices(uid)
    elif page in ('appointments','booking'):
        old=store.reservation(uid)
        if old:
            st.success(t('Reserved for ','بکنگ ')+old['slot']+' PKT')
            location_card(next(q for q in catalog if q['id']==old['qid']))
            if st.button(t('Cancel reservation','بکنگ منسوخ کریں')):
                store.unbook(uid,old['qid'],old['slot']);st.rerun()
        st.caption(t('One slot per account. When due, your booking joins the queue on the next app update once any active ticket ends. Open My token to track it.','ایک اکاؤنٹ پر ایک بکنگ۔ مقررہ وقت پر ایپ کھلنے اور پچھلا ٹوکن ختم ہونے پر قطار میں شامل ہوں گے۔'))
        q=queue_picker('reserve')
        today=datetime.now(queue_store.PK).date()
        d=st.date_input(t('Visit date','تاریخ'),today+queue_store.timedelta(days=1),min_value=today,max_value=today+queue_store.timedelta(days=30))
        taken=store.taken(q['id'],d,uid)
        options=[v for v in queue_store.SLOTS if v not in taken and str(d)+' '+v>datetime.now(queue_store.PK).strftime('%Y-%m-%d %H:%M')]
        if not options:st.info(t('Choose another date.','دوسری تاریخ منتخب کریں۔'));return
        slot=st.selectbox(t('Available time (PKT)','دستیاب وقت'),options)
        if st.button(t('Reschedule','وقت تبدیل کریں') if old else t('Confirm booking','بکنگ کی تصدیق کریں'),type='primary'):
            store.reserve(uid,q['id'],f'{d} {slot}');st.rerun()
    else:
        if st.session_state.get('fresh'):
            st.warning(t('Save this private key before signing out. It cannot be recovered.','لاگ آؤٹ سے پہلے نجی کلید محفوظ کریں۔ دوبارہ حاصل نہیں ہو گی۔'))
            st.code(st.session_state.passkey,language=None)
            if st.button(t('I saved my key','کلید محفوظ کر لی')):st.session_state.fresh=False;st.rerun()
        with st.form('prefs'):
            travel=st.number_input(t('Travel time in minutes','سفر کے منٹ'),0,240,account['travel'])
            enabled=st.checkbox(t('Departure reminders','روانگی کی یاد دہانی'),value=account['reminders'])
            if st.form_submit_button(t('Save preferences','محفوظ کریں')):
                store.settings(uid,travel,enabled);st.success(t('Saved','محفوظ ہو گیا'))
        jump('appointments',primary=True);jump('visitor')


def welcome_icon(kind):
    icons = {
        "visit": '<path d="M4 6h16v4a2 2 0 0 0 0 4v4H4v-4a2 2 0 0 0 0-4V6Z"/><path d="M13 7v2m0 2v2m0 2v2"/>',
        "ticket": '<circle cx="10" cy="10" r="5"/><path d="m14 14 5 5m-9-11v2l2 1"/>',
        "practice": '<path d="M9 4h6m-5 0v6l-5 7a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-7V4M8 15h8"/>',
    }
    st.markdown('<span class="qe-action-icon" aria-hidden="true"><svg viewBox="0 0 24 24" '
                'fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" '
                'stroke-linecap="round" focusable="false">' + icons[kind] + '</svg></span>',
                unsafe_allow_html=True)


page = st.session_state.get("qe_page", "landing")
if (page not in PAGES or (page in ("staff", "admin", "staff_signin") and st.session_state.get("qe_workspace") != "staff")
        or (page == "admin" and not staff_session_unlocked())):
    page = "landing"
with st.container(key="qe_top_menu"):
    choices = ("landing", "ticket", "clinics", "practice")
    for column, destination in zip(st.columns(len(choices)), choices):
        with column:
            st.button(label(destination), icon=PAGES[destination][2], key=f"qe_top_{destination}",
                      type="primary" if page == destination or (page == "practice100" and destination == "practice") else "secondary",
                      on_click=go, args=(destination,), use_container_width=True)
PAGE_GLYPHS = {
    "landing": '<path d="m3 11 9-8 9 8v9H3z"/><path d="M9 20v-6h6v6"/>',
    "practice": '<path d="M9 3h6m-5 0v7l-5 8a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-8V3M8 15h8"/>',
    "practice100": '<circle cx="12" cy="7" r="3"/><path d="M5 20v-2a7 7 0 0 1 14 0v2M3 13v6m-2-3h4m16-3v6m-2-3h4"/>',
    "clinics": '<path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0z"/><circle cx="12" cy="10" r="2"/>',
    "ticket": '<path d="M3 6h18v4a2 2 0 0 0 0 4v4H3v-4a2 2 0 0 0 0-4zM13 8v2m0 2v2m0 2v1"/>',
}
page_glyph = PAGE_GLYPHS.get(page, '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M8 9h8m-8 6h6"/>')
st.markdown(
    f'<header class="qe-topline qe-page-{page}" dir="{"rtl" if urdu else "ltr"}">'
    '<span class="qe-page-glyph" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
    f'{page_glyph}</svg></span><span class="qe-page-stack"><small>QueueEase</small>'
    f'<strong>{escape(label(page))}</strong></span></header>',
    unsafe_allow_html=True,
)
if page == "landing":
    show_landing_hero()
    jump("compare",key="compare_home",primary=True)
    if not account:
        jump("access", key="welcome_signin")
    if account:jump("appointments",key="quick_booking")
    with st.container(key="qe_welcome_actions"):
        st.subheader(t("Start here", "یہاں سے شروع کریں"))
        visitor, my_ticket, practice = st.columns(3)
        with visitor, st.container(key="qe_card_visit"):
            welcome_icon("visit")
            st.markdown("### " + t("Get a token", "ٹوکن لیں"))
            st.write(t("Choose a branch and join the queue.", "برانچ منتخب کر کے قطار میں شامل ہوں۔"))
            st.button(t("I’m a visitor", "میں وزیٹر ہوں"), type="primary", icon=":material/person:",
                      key="qe_choose_visitor", on_click=choose_workspace, args=("visitor",),
                      use_container_width=True)
        with my_ticket, st.container(key="qe_card_ticket"):
            welcome_icon("ticket")
            st.markdown("### " + t("My token", "میرا ٹوکن"))
            st.write(t("Enter the private code on your slip to check your turn.",
                       "اپنی باری دیکھنے کے لیے پرچی والا نجی کوڈ درج کریں۔"))
            st.button(t("Open my token", "میرا ٹوکن کھولیں"), icon=":material/confirmation_number:",
                      key="qe_jump_ticket", on_click=go, args=("ticket",), use_container_width=True)
        with practice, st.container(key="qe_card_practice"):
            welcome_icon("practice")
            st.markdown("### " + t("Practice clinic", "پریکٹس کلینک"))
            st.write(t("Try registration and track a fictional token. No real data.",
                       "فرضی ٹوکن بنائیں اور اس کی باری دیکھیں۔ اصلی معلومات نہیں۔"))
            st.button(t("Try the practice clinic", "پریکٹس کلینک آزمائیں"), icon=":material/science:",
                      key="qe_jump_practice", on_click=go, args=("practice",), use_container_width=True)
    left,right=st.columns(2)
    with left:jump("clinics", t("Find nearby hospitals and clinics", "قریبی ہسپتال اور کلینک تلاش کریں"))
    with right:jump("board")
    branches = {(q["organization"],q["branch"]) for q in catalog}
    counters = {(q["organization"],q["branch"], q["counter"]) for q in catalog}
    stats = st.columns(3)
    stats[0].metric(t("Sample branches", "نمونہ برانچیں"), len(branches))
    stats[1].metric(t("Service queues", "سروس قطاریں"), len(catalog))
    stats[2].metric(t("Sample counters", "نمونہ کاؤنٹرز"), len(counters))
else:
    with st.container(key=f"qe_view_{page}"):
        if page == "visitor":
            show_visitor()
        elif page == "ticket":
            show_ticket_page()
        elif page == "board":
            show_public_display()
        elif page == "practice":
            show_practice_clinic()
        elif page == "practice100":
            from practice_hundred_view import show_practice_hundred
            show_practice_hundred(t, qe_heading)
        elif page == "clinics":
            show_clinic_directory(t, urdu=urdu, heading=qe_heading)
        elif page == "staff":
            show_staff()
        elif page == "staff_signin":
            qe_heading(t("Clinic access", "کلینک رسائی"), label("staff_signin"),
                       t("Use the clinic’s staff passphrase.", "کلینک کا اسٹاف پاس فریز استعمال کریں۔"))
            if unlock():
                jump("staff", t("Open staff counter", "اسٹاف کاؤنٹر کھولیں"), key="open_from_staff_signin", primary=True)
        elif page == "access":
            qe_heading(t("Account", "اکاؤنٹ"), label("access"),
                       t("Choose the right sign-in for you.", "اپنا سائن اِن منتخب کریں۔"))
            left, right = st.columns(2)
            with left, st.container(border=True, key="qe_access_patient"):
                st.subheader(label("signin"))
                st.write(t("Use your private patient access key.", "مریض کی نجی کلید استعمال کریں۔"))
                st.button(label("signin"), key="open_patient_signin", type="primary", icon=PAGES["signin"][2],
                          on_click=open_patient_signin, use_container_width=True)
            with right, st.container(border=True, key="qe_access_staff"):
                st.subheader(label("staff_signin"))
                st.write(t("For authorised clinic staff only.", "صرف مجاز کلینک اسٹاف کے لیے۔"))
                st.button(label("staff_signin"), key="open_staff_signin", type="primary", icon=PAGES["staff_signin"][2],
                          on_click=choose_workspace, args=("staff",), use_container_width=True)
        else:
            try:
                show_workspace(page)
            except QueueError as e:show_error(e)
            except SQLAlchemyError:st.warning(t("Please refresh and try again.","دوبارہ کوشش کریں۔"))

