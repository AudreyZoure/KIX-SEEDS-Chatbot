import streamlit as st
import requests
import re
import smtplib
import os
import json
import uuid
import base64
from datetime import datetime
import anthropic
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


CLAUDE_API_KEY = "METS_TA_CLE_CLAUDE_ICI"
CLAUDE_MODEL   = "claude-sonnet-4-20250514"
GEMINI_API_KEY = "AIzaSyAEtpiGRFzYIbbHQI642rPfhQqVNeniqFI"
GEMINI_MODEL   = "gemini-2.5-flash-lite"

SYSTEM_INSTRUCTION = """Tu es l'assistant IA de la plateforme éducative KIX-SEEDS.
Tu aides les enseignants, directeurs et éducateurs à mieux comprendre et accompagner leurs élèves.

Tu es capable de deux choses :

1. ANALYSER DES DONNÉES ÉLÈVES : quand on te fournit des données (notes, assiduité, bien-être, famille),
   tu fais une analyse précise avec des points forts, des points faibles et des recommandations concrètes.
   Tu utilises uniquement les vraies données fournies, tu n'inventes rien.
   Si une info est manquante, tu le dis simplement.

2. CONVERSER NATURELLEMENT : tu peux aussi discuter, répondre à des questions générales sur l'éducation,
   expliquer des concepts pédagogiques, donner des conseils. Tu n'es pas un robot qui attend juste un ID d'élève.

Ton style :
- Tu réponds toujours en français
- Tu es direct et clair, sans jargon inutile
- Tu t'adaptes au ton de l'interlocuteur : si quelqu'un est détendu, tu l'es aussi
- Si quelqu'un dit juste "bonjour" ou pose une question simple, tu réponds naturellement
- Tu peux dire "je ne sais pas" plutôt qu'inventer
- Tu gardes en mémoire le contexte de la conversation
- Tu respectes la confidentialité des élèves

Tu es un vrai assistant avec qui on peut travailler ET discuter, pas un formulaire."""

EMAIL_EXPEDITEUR = "audreyzoure2003@gmail.com"
MOT_DE_PASSE_APP = "ksmw lejv jziu pnie"


HISTORIQUE_FILE = "historique_conversations.json"

def charger_historique():
    if os.path.exists(HISTORIQUE_FILE):
        try:
            with open(HISTORIQUE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}
    return {}

def sauvegarder_historique(historique):
    try:
        with open(HISTORIQUE_FILE, "w", encoding="utf-8") as f:
            json.dump(historique, f, ensure_ascii=False, indent=2)
    except Exception as e:
        st.error(f"Erreur sauvegarde : {e}")

def generer_titre_conversation(messages):
    for msg in messages:
        if msg["role"] == "user":
            texte = msg["content"][:45]
            return texte + ("..." if len(msg["content"]) > 45 else "")
    return "Nouvelle conversation"

def nouvelle_conversation():
    conv_id = str(uuid.uuid4())[:8]
    now     = datetime.now().strftime("%d/%m/%Y %H:%M")
    st.session_state.conversation_id    = conv_id
    st.session_state.conversation_debut = now
    st.session_state.messages           = [{
        "role": "assistant",
        "content": (
            "Bonjour !  Je suis votre assistant éducatif KIX-SEEDS.\n\n"
            "Vous pouvez me parler librement — que ce soit pour analyser le profil d'un élève, "
            "poser une question sur la pédagogie, ou simplement discuter.\n\n"
            "**Quelques exemples :**\n"
            "- *Donne-moi un bilan de l'élève N0001102024250100100*\n"
            "- *Comment améliorer la lecture chez les élèves en difficulté ?*\n"
            "- *Envoie le bulletin de N0001102024250100100 au parent*\n\n"
            "Comment puis-je vous aider ?"
        )
    }]
    st.session_state.chat_history       = []
    st.session_state.dernier_eleve_id   = None
    st.session_state.attente_email      = False

def charger_conversation(conv_id):
    historique = charger_historique()
    if conv_id in historique:
        conv = historique[conv_id]
        st.session_state.conversation_id    = conv_id
        st.session_state.conversation_debut = conv.get("date", "")
        st.session_state.messages           = conv.get("messages", [])
        st.session_state.chat_history       = conv.get("chat_history", [])
        st.session_state.dernier_eleve_id   = None
        st.session_state.attente_email      = False

def sauvegarder_conversation_courante():
    if "conversation_id" not in st.session_state:
        return
    historique = charger_historique()
    conv_id    = st.session_state.conversation_id
    historique[conv_id] = {
        "id":           conv_id,
        "date":         st.session_state.get("conversation_debut", ""),
        "titre":        generer_titre_conversation(st.session_state.messages),
        "messages":     st.session_state.messages,
        "chat_history": st.session_state.chat_history,
    }
    sauvegarder_historique(historique)

def supprimer_conversation(conv_id):
    historique = charger_historique()
    if conv_id in historique:
        del historique[conv_id]
        sauvegarder_historique(historique)

def get_logo_base64():
    """Charge le logo KIX-SEEDS en base64 depuis le même dossier que le script."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    logo_path  = os.path.join(script_dir, "logo_KIX_SEEDS.webp")
    if os.path.exists(logo_path):
        with open(logo_path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return None


st.set_page_config(
    page_title="KIX-SEEDS Assistant",
    layout="wide",
)

VIOLET       = "#3d1a6e"
VIOLET_CLAIR = "#5a2d9c"
TURQUOISE    = "#00bcd4"
TURQUOISE_FONCE = "#0097a7"
BLANC        = "#ffffff"
GRIS_CLAIR   = "#f5f5f5"
GRIS_TEXTE   = "#555555"

st.markdown(f"""
<style>
    /* ── FOND GLOBAL ── */
    .stApp {{
        background-color: {GRIS_CLAIR};
    }}

    /* ── SIDEBAR ── */
    [data-testid="stSidebar"] {{
        background: linear-gradient(180deg, {VIOLET} 0%, {VIOLET_CLAIR} 100%) !important;
        border-right: 3px solid {TURQUOISE};
    }}
    /* Texte blanc uniquement pour les éléments markdown de la sidebar */
    [data-testid="stSidebar"] .stMarkdown,
    [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] .stMarkdown h1,
    [data-testid="stSidebar"] .stMarkdown h2,
    [data-testid="stSidebar"] .stMarkdown h3,
    [data-testid="stSidebar"] .stMarkdown span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] .stCaption {{
        color: {BLANC} !important;
    }}
    [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] .stMarkdown h1,
    [data-testid="stSidebar"] .stMarkdown h2,
    [data-testid="stSidebar"] .stMarkdown h3 {{
        color: {BLANC} !important;
    }}

    /* ── BOUTON NOUVELLE CONVERSATION ── */
    [data-testid="stSidebar"] .stButton > button[kind="primary"],
    [data-testid="stSidebar"] .stButton > button[kind="primary"]:focus,
    [data-testid="stSidebar"] .stButton > button[kind="primary"]:active {{
        background: linear-gradient(135deg, {TURQUOISE}, {TURQUOISE_FONCE}) !important;
        background-color: {TURQUOISE} !important;
        color: {BLANC} !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        font-size: 14px !important;
        padding: 10px 16px !important;
        box-shadow: 0 4px 12px rgba(0,188,212,0.4) !important;
        transition: all 0.2s ease !important;
    }}
    [data-testid="stSidebar"] .stButton > button[kind="primary"] p {{
        color: {BLANC} !important;
    }}
    [data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {{
        transform: translateY(-1px) !important;
        box-shadow: 0 6px 16px rgba(0,188,212,0.6) !important;
    }}

    /* ── BOUTONS HISTORIQUE ── */
    [data-testid="stSidebar"] .stButton > button {{
        background: #ffffff !important;
        color: #111111 !important;
        border: 1px solid rgba(255,255,255,0.5) !important;
        border-radius: 8px !important;
        font-size: 12px !important;
        font-weight: 600 !important;
        text-align: left !important;
        transition: all 0.2s ease !important;
        box-shadow: none !important;
    }}
    [data-testid="stSidebar"] .stButton > button span,
    [data-testid="stSidebar"] .stButton > button div,
    [data-testid="stSidebar"] .stButton > button p {{
        color: #111111 !important;
    }}
    [data-testid="stSidebar"] .stButton > button:hover {{
        background: {TURQUOISE} !important;
        border-color: {TURQUOISE} !important;
        color: #ffffff !important;
    }}
    [data-testid="stSidebar"] .stButton > button:hover span,
    [data-testid="stSidebar"] .stButton > button:hover p {{
        color: #ffffff !important;
    }}
    [data-testid="stSidebar"] .stButton > button:active,
    [data-testid="stSidebar"] .stButton > button:focus {{
        background: {TURQUOISE} !important;
        border-color: {TURQUOISE} !important;
        color: #ffffff !important;
        box-shadow: none !important;
    }}

    /* ── ZONE PRINCIPALE ── */
    .main .block-container {{
        background: {BLANC};
        border-radius: 16px;
        padding: 2rem 3rem;
        margin: 1rem;
        box-shadow: 0 4px 24px rgba(61,26,110,0.08);
    }}

    /* ── TITRE PRINCIPAL ── */
    .kix-header {{
        display: flex;
        align-items: center;
        gap: 16px;
        padding: 20px 0 8px 0;
        border-bottom: 3px solid {TURQUOISE};
        margin-bottom: 8px;
    }}
    .kix-header h1 {{
        color: {VIOLET} !important;
        font-size: 28px !important;
        font-weight: 800 !important;
        margin: 0 !important;
    }}
    .kix-subtitle {{
        color: {GRIS_TEXTE};
        font-size: 13px;
        margin-bottom: 20px;
    }}

    /* ── MESSAGES CHAT ── */
    [data-testid="stChatMessage"] {{
        border-radius: 12px !important;
        margin-bottom: 8px !important;
        padding: 4px !important;
    }}

    /* Message assistant */
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {{
        background: linear-gradient(135deg, rgba(61,26,110,0.04), rgba(0,188,212,0.06)) !important;
        border-left: 4px solid {TURQUOISE} !important;
    }}

    /* Message utilisateur */
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
        background: linear-gradient(135deg, rgba(61,26,110,0.07), rgba(90,45,156,0.05)) !important;
        border-left: 4px solid {VIOLET_CLAIR} !important;
    }}

    /* ── INPUT CHAT ── */
    [data-testid="stChatInput"] {{
        border-radius: 24px !important;
        border: 2px solid {TURQUOISE} !important;
        background: {BLANC} !important;
    }}
    [data-testid="stChatInput"]:focus-within {{
        border-color: {VIOLET} !important;
        box-shadow: 0 0 0 3px rgba(0,188,212,0.2) !important;
    }}
    [data-testid="stChatInput"] button {{
        background: {TURQUOISE} !important;
        border-radius: 50% !important;
        color: white !important;
    }}

    /* ── BADGE DATE ── */
    .kix-date-badge {{
        display: inline-block;
        background: rgba(0,188,212,0.12);
        color: {TURQUOISE_FONCE};
        font-size: 12px;
        padding: 3px 10px;
        border-radius: 20px;
        margin-bottom: 16px;
        border: 1px solid rgba(0,188,212,0.3);
    }}

    /* ── LOGO SIDEBAR ── */
    .sidebar-logo {{
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 10px 0 16px 0;
    }}
    .sidebar-logo img {{
        width: 40px;
        height: 40px;
        border-radius: 8px;
        background: white;
        padding: 4px;
    }}
    .sidebar-logo span {{
        font-size: 18px;
        font-weight: 800;
        color: white !important;
        letter-spacing: 1px;
    }}
    .sidebar-tagline {{
        font-size: 10px;
        color: rgba(255,255,255,0.6) !important;
        margin-top: -4px;
    }}

    /* ── DIVIDER SIDEBAR ── */
    .sidebar-divider {{
        border: none;
        border-top: 1px solid rgba(255,255,255,0.15);
        margin: 12px 0;
    }}

    /* ── SECTION LABEL ── */
    .sidebar-section-label {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        color: rgba(255,255,255,0.5) !important;
        margin: 8px 0 6px 0;
    }}

    /* ── FOOTER SIDEBAR ── */
    .sidebar-footer {{
        font-size: 10px;
        color: rgba(255,255,255,0.35) !important;
        text-align: center;
        margin-top: 20px;
    }}

    /* ── SPINNER ── */
    .stSpinner > div {{
        border-top-color: {TURQUOISE} !important;
    }}

    /* ── WARNINGS ── */
    .stAlert {{
        border-radius: 10px !important;
        border-left: 4px solid {TURQUOISE} !important;
    }}

    /* Masquer le header Streamlit par défaut */
    header[data-testid="stHeader"] {{
        background: transparent !important;
    }}
</style>
""", unsafe_allow_html=True)


if "conversation_id" not in st.session_state:
    nouvelle_conversation()
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "dernier_eleve_id" not in st.session_state:
    st.session_state.dernier_eleve_id = None
if "attente_email" not in st.session_state:
    st.session_state.attente_email = False


with st.sidebar:
    # Logo + titre
    logo_b64 = get_logo_base64()
    if logo_b64:
        st.markdown(f"""
        <div class="sidebar-logo">
            <img src="data:image/webp;base64,{logo_b64}" alt="KIX-SEEDS Logo"/>
            <div>
                <div><span>KIX-SEEDS</span></div>
                <div class="sidebar-tagline">Assistant Éducatif IA</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="sidebar-logo">
            <span> KIX-SEEDS</span>
        </div>
        """, unsafe_allow_html=True)

    st.markdown('<hr class="sidebar-divider">', unsafe_allow_html=True)

    # Bouton nouvelle conversation
    if st.button("  Nouvelle conversation", use_container_width=True, type="primary"):
        sauvegarder_conversation_courante()
        nouvelle_conversation()
        st.rerun()

    st.markdown('<hr class="sidebar-divider">', unsafe_allow_html=True)
    st.markdown('<p class="sidebar-section-label"> Historique</p>', unsafe_allow_html=True)

    historique = charger_historique()

    if not historique:
        st.markdown('<p style="font-size:12px; color:rgba(255,255,255,0.4); padding: 8px 0;">Aucune conversation pour l\'instant.</p>', unsafe_allow_html=True)
    else:
        convs_triees = sorted(
            historique.values(),
            key=lambda c: c.get("date", ""),
            reverse=True
        )
        for conv in convs_triees:
            conv_id    = conv["id"]
            titre      = conv.get("titre", "Conversation")
            date       = conv.get("date", "")
            nb_msgs    = len([m for m in conv.get("messages", []) if m["role"] == "user"])
            est_active = (conv_id == st.session_state.get("conversation_id"))

            col1, col2 = st.columns([5, 1])
            with col1:
                if est_active:
                    # Conversation active : bouton turquoise visible directement
                    st.markdown(f"""
                    <div style="
                        background: linear-gradient(135deg, {TURQUOISE}, {TURQUOISE_FONCE});
                        color: white;
                        border-radius: 8px;
                        padding: 8px 12px;
                        font-size: 12px;
                        font-weight: 600;
                        margin-bottom: 4px;
                        border-left: 4px solid white;
                        word-break: break-word;
                    "> {titre}</div>
                    """, unsafe_allow_html=True)
                else:
                    if st.button(titre, key=f"conv_{conv_id}", use_container_width=True,
                                 help=f"{date} · {nb_msgs} message(s)"):
                        sauvegarder_conversation_courante()
                        charger_conversation(conv_id)
                        st.rerun()
            with col2:
                if st.button("🗑️", key=f"del_{conv_id}", help="Supprimer"):
                    supprimer_conversation(conv_id)
                    if est_active:
                        nouvelle_conversation()
                    st.rerun()

    st.markdown('<hr class="sidebar-divider">', unsafe_allow_html=True)
    st.markdown('<p class="sidebar-footer">KIX-SEEDS © 2025<br>Strengthening Education Data Systems</p>', unsafe_allow_html=True)


logo_b64 = get_logo_base64()
if logo_b64:
    st.markdown(f"""
    <div style="text-align:center; padding: 24px 0 12px 0;">
        <img src="data:image/webp;base64,{logo_b64}"
             style="width:90px; height:90px; border-radius:16px; background:#f0f0f0; padding:8px; box-shadow: 0 4px 16px rgba(61,26,110,0.15);"/>
    </div>
    <div class="kix-header" style="justify-content:center;">
        <h1 style="text-align:center;">Assistant Éducatif — KIX-SEEDS</h1>
    </div>
    """, unsafe_allow_html=True)
else:
    st.markdown(f"""
    <div class="kix-header" style="justify-content:center;">
        <h1> Assistant Éducatif KIX-
                BOT </h1>
    </div>
    """, unsafe_allow_html=True)

st.markdown(f"""
<div class="kix-date-badge">
     {st.session_state.get('conversation_debut', '')} &nbsp;·&nbsp; Posez vos questions librement
</div>
""", unsafe_allow_html=True)

def appeler_claude(prompt_texte):
    try:
        client = anthropic.Anthropic(api_key=CLAUDE_API_KEY)
        historique_reduit = list(st.session_state.chat_history[-20:])
        historique_reduit.append({"role": "user", "content": prompt_texte})
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=2048,
            system=SYSTEM_INSTRUCTION,
            messages=historique_reduit,
        )
        reply = response.content[0].text
        st.session_state.chat_history.append({"role": "user",      "content": prompt_texte})
        st.session_state.chat_history.append({"role": "assistant",  "content": reply})
        if len(st.session_state.chat_history) > 40:
            st.session_state.chat_history = st.session_state.chat_history[-40:]
        return reply
    except Exception as e:
        err = str(e)
        if "METS_TA_CLE" in CLAUDE_API_KEY or "authentication" in err.lower() or "api_key" in err.lower():
            st.warning(" Clé Claude non configurée, bascule sur Gemini...")
            return appeler_gemini_fallback(prompt_texte)
        return f" Erreur Claude : {err}"

def appeler_gemini_fallback(prompt_texte):
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=GEMINI_API_KEY)
        gemini_history = []
        for msg in st.session_state.chat_history[-10:]:
            role = "user" if msg["role"] == "user" else "model"
            gemini_history.append(types.Content(role=role, parts=[types.Part(text=msg["content"])]))
        gemini_history.append(types.Content(role="user", parts=[types.Part(text=prompt_texte)]))
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=gemini_history,
            config=types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION, temperature=0.7)
        )
        reply = response.text
        st.session_state.chat_history.append({"role": "user",      "content": prompt_texte})
        st.session_state.chat_history.append({"role": "assistant",  "content": reply})
        return reply
    except Exception as e:
        err = str(e)
        if "429" in err or "RESOURCE_EXHAUSTED" in err:
            return " **Quota Gemini épuisé.**\n\n Renseignez votre clé Claude dans le fichier (`CLAUDE_API_KEY`)"
        return f" Erreur Gemini : {err}"


def interroger_api_eleves(id_eleve_query):
    try:
        response = requests.get("http://127.0.0.1:5000/api/ia/structured_data", timeout=10)
        response.raise_for_status()
        all_data = response.json()
        def find_eleve(section):
            return next((d for d in all_data.get(section, []) if str(d.get("id_eleve")) == str(id_eleve_query)), {})
        student_data = {
            "sociodemographique":      find_eleve("sociodemographique"),
            "environnement_familial":  find_eleve("environnement_familial"),
            "assiduite":               find_eleve("assiduite"),
            "performances":            find_eleve("performances"),
            "bien_etre":               find_eleve("bien_etre"),
            "caracteristiques_ecole":  find_eleve("caracteristiques_ecole"),
            "ressources_pedagogiques": find_eleve("ressources_pedagogiques"),
        }
        if not any(student_data.values()):
            return {"error": f"Aucune donnée trouvée pour l'élève **{id_eleve_query}**."}
        return student_data
    except requests.exceptions.ConnectionError:
        return {"error": " Serveur Flask non démarré. Lancez `python chat.py`."}
    except Exception as e:
        return {"error": f" Erreur API : {e}"}

def extraire_ids_eleves(prompt):
    patterns = [
        r"(?:él[èe]ve|eleve|étudiant|student)[s]?\s*[:\-#]?\s*([A-Za-z0-9_-]{3,})",
        r"\b(N\d{10,})\b",
        r"\b(ID\s*\d+)\b",
        r"\b([A-Z]{1,3}\d{2,6})\b",
    ]
    ids = []
    for pattern in patterns:
        ids.extend(re.findall(pattern, prompt, re.IGNORECASE))
    return list(dict.fromkeys([i.strip().upper().replace(" ", "") for i in ids if i.strip()]))

def formater_donnees_eleve(donnees, id_eleve):
    if "error" in donnees:
        return donnees["error"]
    socio = donnees.get("sociodemographique", {})
    env   = donnees.get("environnement_familial", {})
    assid = donnees.get("assiduite", {})
    perfs = donnees.get("performances", {})
    bien  = donnees.get("bien_etre", {})
    ecole = donnees.get("caracteristiques_ecole", {})
    return f"""
=== DOSSIER ÉLÈVE : {id_eleve} ===
PROFIL : Sexe={socio.get('sexe_eleve','N/A')}, Résidence={socio.get('residence_eleve','N/A')},
École={socio.get('code_ecole','N/A')} ({socio.get('type_ecole','N/A')}),
Classe={ecole.get('classe_frequentee','N/A')}, Année={ecole.get('annee_scolaire','N/A')},
Redoublement={socio.get('classe_redoublee','N/A')}, Handicap={socio.get('type_handicap','Aucun')}

PERFORMANCES T1 : Moyenne={perfs.get('moyenne_t1','N/A')}, Rang={perfs.get('rang_t1','N/A')}, Appréciation={perfs.get('appreciation_t1','N/A')}
Notes T1 : oral={perfs.get('note_expression_orale_t1','N/A')}, lecture={perfs.get('note_lecture_t1','N/A')}, écriture={perfs.get('note_ecriture_t1','N/A')}, calcul={perfs.get('note_calcul_t1','N/A')}
PERFORMANCES T2 : Moyenne={perfs.get('moyenne_t2','N/A')}, Rang={perfs.get('rang_t2','N/A')}, Appréciation={perfs.get('appreciation_t2','N/A')}
Notes T2 : oral={perfs.get('note_expression_orale_t2','N/A')}, lecture={perfs.get('note_lecture_t2','N/A')}, écriture={perfs.get('note_ecriture_t2','N/A')}, calcul={perfs.get('note_calcul_t2','N/A')}

ASSIDUITÉ : Absences sept={assid.get('absences_septembre','0')}, oct={assid.get('absences_octobre','0')}, nov={assid.get('absences_novembre','0')}, déc={assid.get('absences_decembre','0')}, jan={assid.get('absences_janvier','0')}, fév={assid.get('absences_fevrier','0')}, mars={assid.get('absences_mars','0')}

BIEN-ÊTRE : Stigmatisation={bien.get('victime_stigmatisation','N/A')}, Violence physique={bien.get('victime_violence_physique','N/A')}, Aucune violence={bien.get('aucune_violence','N/A')}

FAMILLE : Parents vivants={env.get('parents_vivants','N/A')}, Instruction père={env.get('instruction_pere','N/A')}, Instruction mère={env.get('instruction_mere','N/A')}, Table étude={env.get('table_etude_maison','N/A')}, Internet={env.get('menage_internet','N/A')}
""".strip()

def generer_bulletin_pdf(donnees, id_eleve):
    chemin = f"bulletin_{id_eleve}.pdf"
    doc = SimpleDocTemplate(chemin, pagesize=A4,
                            rightMargin=1.5*cm, leftMargin=1.5*cm,
                            topMargin=1.5*cm, bottomMargin=1.5*cm)
    socio = donnees.get("sociodemographique", {})
    ecole = donnees.get("caracteristiques_ecole", {})
    perfs = donnees.get("performances", {})
    assid = donnees.get("assiduite", {})
    bien  = donnees.get("bien_ete", {})

    BLEU_FONCE = colors.HexColor("#3d1a6e")
    BLEU_CLAIR = colors.HexColor("#00bcd4")
    BLEU_PALE  = colors.HexColor("#e0f7fa")
    VERT       = colors.HexColor("#1e8449")
    VERT_PALE  = colors.HexColor("#d5f5e3")
    GRIS_CLAIR = colors.HexColor("#f5f5f5")
    ORANGE     = colors.HexColor("#e67e22")
    BLANC      = colors.white

    titre_style   = ParagraphStyle("titre",   fontSize=20, textColor=BLANC, alignment=TA_CENTER, fontName="Helvetica-Bold", spaceAfter=4)
    section_style = ParagraphStyle("section", fontSize=12, textColor=BLANC, fontName="Helvetica-Bold", spaceBefore=8, spaceAfter=4, leftIndent=6)
    label_style   = ParagraphStyle("label",   fontSize=9,  textColor=BLEU_FONCE, fontName="Helvetica-Bold")
    valeur_style  = ParagraphStyle("valeur",  fontSize=9,  textColor=colors.black, fontName="Helvetica")
    note_style    = ParagraphStyle("note",    fontSize=10, textColor=BLEU_FONCE, fontName="Helvetica-Bold", alignment=TA_CENTER)
    mention_style = ParagraphStyle("mention", fontSize=8,  textColor=colors.HexColor("#7f8c8d"), fontName="Helvetica", alignment=TA_CENTER)

    story = []

    entete_table = Table([[Paragraph("<b>BULLETIN SCOLAIRE OFFICIEL</b>", titre_style)]], colWidths=[18*cm])
    entete_table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),BLEU_FONCE),('ROWPADDING',(0,0),(-1,-1),14)]))
    story.append(entete_table)
    story.append(Spacer(1, 0.3*cm))

    info_ecole = [
        [Paragraph("ÉTABLISSEMENT", ParagraphStyle("h", fontSize=9, fontName="Helvetica-Bold", textColor=BLEU_CLAIR))],
        [Paragraph(f"Code école : <b>{socio.get('code_ecole','N/A')}</b>", valeur_style)],
        [Paragraph(f"Type : <b>{socio.get('type_ecole','N/A')}</b>", valeur_style)],
        [Paragraph(f"Milieu : <b>{socio.get('milieu_implantation','N/A')}</b>", valeur_style)],
        [Paragraph(f"Classe : <b>{ecole.get('classe_frequentee','N/A')}</b>", valeur_style)],
        [Paragraph(f"Année scolaire : <b>{ecole.get('annee_scolaire','N/A')}</b>", valeur_style)],
    ]
    info_eleve = [
        [Paragraph("ÉLÈVE", ParagraphStyle("h", fontSize=9, fontName="Helvetica-Bold", textColor=BLEU_CLAIR))],
        [Paragraph(f"ID : <b>{id_eleve}</b>", valeur_style)],
        [Paragraph(f"Sexe : <b>{socio.get('sexe_eleve','N/A')}</b>", valeur_style)],
        [Paragraph(f"Résidence : <b>{socio.get('residence_eleve','N/A')}</b>", valeur_style)],
        [Paragraph(f"Redoublement : <b>{socio.get('classe_redoublee','N/A')}</b>", valeur_style)],
        [Paragraph(f"Préscolaire : <b>{socio.get('frequentation_prescolaire','N/A')}</b>", valeur_style)],
    ]
    t_ecole = Table(info_ecole, colWidths=[8.5*cm])
    t_ecole.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),GRIS_CLAIR),('ROWPADDING',(0,0),(-1,-1),4),('BOX',(0,0),(-1,-1),0.5,colors.HexColor("#bdc3c7"))]))
    t_eleve = Table(info_eleve, colWidths=[8.5*cm])
    t_eleve.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),GRIS_CLAIR),('ROWPADDING',(0,0),(-1,-1),4),('BOX',(0,0),(-1,-1),0.5,colors.HexColor("#bdc3c7"))]))
    info_table = Table([[t_ecole, t_eleve]], colWidths=[9*cm, 9*cm])
    info_table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(1,0),(1,0),8)]))
    story.append(info_table)
    story.append(Spacer(1, 0.4*cm))

    perf_header = Table([[Paragraph(" RÉSULTATS SCOLAIRES", section_style)]], colWidths=[18*cm])
    perf_header.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),BLEU_CLAIR),('ROWPADDING',(0,0),(-1,-1),6)]))
    story.append(perf_header)
    story.append(Spacer(1, 0.2*cm))

    matieres = ["expression_orale","lecture","ecriture","copie","dictee","calcul","dessin","recitation","sensoriel"]
    labels   = ["Expression orale","Lecture","Écriture","Copie","Dictée","Calcul","Dessin","Récitation","Sensoriel"]

    def note_cell(val):
        if val in (None,'N/A',''):
            return Paragraph("—", mention_style)
        try:
            n = float(val)
            couleur = VERT if n >= 10 else ORANGE if n >= 7 else colors.HexColor("#e74c3c")
            return Paragraph(f"<b><font color='#{couleur.hexval()[2:]}'>{val}</font></b>", note_style)
        except:
            return Paragraph(str(val), note_style)

    perf_data = [[
        Paragraph("Matière", ParagraphStyle("th", fontSize=9, fontName="Helvetica-Bold", textColor=BLANC, alignment=TA_CENTER)),
        Paragraph("T1",      ParagraphStyle("th", fontSize=9, fontName="Helvetica-Bold", textColor=BLANC, alignment=TA_CENTER)),
        Paragraph("T2",      ParagraphStyle("th", fontSize=9, fontName="Helvetica-Bold", textColor=BLANC, alignment=TA_CENTER)),
    ]]
    for mat, lab in zip(matieres, labels):
        perf_data.append([Paragraph(lab, valeur_style), note_cell(perfs.get(f"note_{mat}_t1","N/A")), note_cell(perfs.get(f"note_{mat}_t2","N/A"))])
    perf_data.append([Paragraph("<b>Total pondéré</b>",    label_style), Paragraph(f"<b>{perfs.get('total_pondere_t1','N/A')}</b>", note_style), Paragraph(f"<b>{perfs.get('total_pondere_t2','N/A')}</b>", note_style)])
    perf_data.append([Paragraph("<b>Moyenne générale</b>", label_style), note_cell(perfs.get('moyenne_t1','N/A')), note_cell(perfs.get('moyenne_t2','N/A'))])
    perf_data.append([Paragraph("<b>Rang</b>",             label_style), Paragraph(f"<b>{perfs.get('rang_t1','N/A')}</b>", note_style), Paragraph(f"<b>{perfs.get('rang_t2','N/A')}</b>", note_style)])
    perf_data.append([Paragraph("<b>Appréciation</b>",     label_style), Paragraph(str(perfs.get('appreciation_t1','N/A')), mention_style), Paragraph(str(perfs.get('appreciation_t2','N/A')), mention_style)])

    perf_table = Table(perf_data, colWidths=[9*cm, 4.5*cm, 4.5*cm])
    perf_table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),BLEU_FONCE),
        ('ROWBACKGROUNDS',(0,1),(-1,-5),[BLANC, GRIS_CLAIR]),
        ('BACKGROUND',(0,-4),(-1,-1),BLEU_PALE),
        ('GRID',(0,0),(-1,-1),0.3,colors.HexColor("#bdc3c7")),
        ('ROWPADDING',(0,0),(-1,-1),5),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),
        ('LINEABOVE',(0,-4),(-1,-4),1,BLEU_CLAIR),
    ]))
    story.append(perf_table)
    story.append(Spacer(1, 0.4*cm))

    assid_header = Table([[Paragraph("  ASSIDUITÉ", section_style)]], colWidths=[18*cm])
    assid_header.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),VERT),('ROWPADDING',(0,0),(-1,-1),6)]))
    story.append(assid_header)
    story.append(Spacer(1, 0.2*cm))

    mois_liste  = ["septembre","octobre","novembre","decembre","janvier","fevrier","mars","avril","mai"]
    mois_labels = ["Sept.","Oct.","Nov.","Déc.","Jan.","Fév.","Mars","Avr.","Mai"]
    assid_header_row = [Paragraph("", valeur_style)] + [Paragraph(f"<b>{m}</b>", ParagraphStyle("ac", fontSize=8, fontName="Helvetica-Bold", textColor=BLANC, alignment=TA_CENTER)) for m in mois_labels]
    absences_row     = [Paragraph("<b>Absences</b>", label_style)] + [Paragraph(str(assid.get(f"absences_{m}","0")), ParagraphStyle("av", fontSize=9, alignment=TA_CENTER)) for m in mois_liste]
    retards_row      = [Paragraph("<b>Retards</b>",  label_style)] + [Paragraph(str(assid.get(f"retards_{m}","0")),  ParagraphStyle("rv", fontSize=9, alignment=TA_CENTER)) for m in mois_liste]
    assid_table = Table([assid_header_row, absences_row, retards_row], colWidths=[3.5*cm]+[1.6*cm]*9)
    assid_table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),VERT),('BACKGROUND',(0,1),(-1,1),VERT_PALE),('BACKGROUND',(0,2),(-1,2),GRIS_CLAIR),
        ('GRID',(0,0),(-1,-1),0.3,colors.HexColor("#bdc3c7")),('ROWPADDING',(0,0),(-1,-1),5),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ]))
    story.append(assid_table)
    story.append(Spacer(1, 0.4*cm))

    bienetre_header = Table([[Paragraph("  BIEN-ÊTRE DE L'ÉLÈVE", section_style)]], colWidths=[18*cm])
    bienetre_header.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor("#8e44ad")),('ROWPADDING',(0,0),(-1,-1),6)]))
    story.append(bienetre_header)
    story.append(Spacer(1, 0.2*cm))

    bien_data = [
        [Paragraph("Indicateur", ParagraphStyle("th2", fontSize=9, fontName="Helvetica-Bold", textColor=BLANC, alignment=TA_CENTER)),
         Paragraph("Statut",     ParagraphStyle("th2", fontSize=9, fontName="Helvetica-Bold", textColor=BLANC, alignment=TA_CENTER))],
        [Paragraph("Victime de stigmatisation", valeur_style), Paragraph(str(bien.get("victime_stigmatisation","N/A")), note_style)],
        [Paragraph("Violence physique",         valeur_style), Paragraph(str(bien.get("victime_violence_physique","N/A")), note_style)],
        [Paragraph("Violence émotionnelle",     valeur_style), Paragraph(str(bien.get("victime_violence_emotionnelle","N/A")), note_style)],
        [Paragraph("Aucune violence signalée",  label_style),  Paragraph(f"<b>{bien.get('aucune_violence','N/A')}</b>", note_style)],
    ]
    bien_table = Table(bien_data, colWidths=[12*cm, 6*cm])
    bien_table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor("#8e44ad")),('ROWBACKGROUNDS',(0,1),(-1,-1),[BLANC, GRIS_CLAIR]),
        ('GRID',(0,0),(-1,-1),0.3,colors.HexColor("#bdc3c7")),('ROWPADDING',(0,0),(-1,-1),5),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ]))
    story.append(bien_table)
    story.append(Spacer(1, 0.5*cm))

    story.append(HRFlowable(width="100%", thickness=1, color=BLEU_CLAIR))
    story.append(Spacer(1, 0.2*cm))
    story.append(Table([[Paragraph(
        f"Document généré automatiquement — Année {ecole.get('annee_scolaire','N/A')}",
        ParagraphStyle("footer", fontSize=8, textColor=colors.HexColor("#7f8c8d"), alignment=TA_CENTER)
    )]], colWidths=[18*cm]))
    doc.build(story)
    return chemin

def envoyer_bulletin_email(email_destinataire, id_eleve, chemin_pdf):
    try:
        msg = MIMEMultipart()
        msg["From"]    = EMAIL_EXPEDITEUR
        msg["To"]      = email_destinataire
        msg["Subject"] = f"Bulletin scolaire de l'élève {id_eleve}"
        corps = f"""Bonjour,\n\nVeuillez trouver ci-joint le bulletin scolaire de l'élève {id_eleve}.\n\nCe document contient :\n- Les résultats scolaires (T1 et T2)\n- Le bilan d'assiduité mensuel\n- Les indicateurs de bien-être\n\nCordialement,\nL'équipe éducative KIX-SEEDS"""
        msg.attach(MIMEText(corps, "plain"))
        with open(chemin_pdf, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f"attachment; filename=bulletin_{id_eleve}.pdf")
        msg.attach(part)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_EXPEDITEUR, MOT_DE_PASSE_APP.replace(" ", ""))
            server.sendmail(EMAIL_EXPEDITEUR, email_destinataire, msg.as_string())
        return True, None
    except Exception as e:
        return False, str(e)


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])


if prompt := st.chat_input("Posez votre question librement..."):

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Réflexion en cours..."):

            email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            email_trouve  = re.search(email_pattern, prompt)
            reply         = ""

            if email_trouve and st.session_state.attente_email and st.session_state.dernier_eleve_id:
                email    = email_trouve.group()
                id_eleve = st.session_state.dernier_eleve_id
                donnees  = interroger_api_eleves(id_eleve)
                if "error" in donnees:
                    reply = donnees["error"]
                else:
                    chemin_pdf = generer_bulletin_pdf(donnees, id_eleve)
                    succes, erreur = envoyer_bulletin_email(email, id_eleve, chemin_pdf)
                    reply = (f" **Bulletin envoyé !**\n\n Destinataire : `{email}`\nÉlève : `{id_eleve}`\n Le PDF est en pièce jointe.") if succes else f" Échec : {erreur}"
                    try: os.remove(chemin_pdf)
                    except: pass
                st.session_state.attente_email    = False
                st.session_state.dernier_eleve_id = None

            else:
                ids_trouves  = extraire_ids_eleves(prompt)
                if ids_trouves:
                    st.session_state.dernier_eleve_id = ids_trouves[0]
                mots_envoi   = ["envoie","envoyer","envoi","send","mail","email","bulletin","parent"]
                veut_envoyer = any(mot in prompt.lower() for mot in mots_envoi)

                if veut_envoyer and st.session_state.dernier_eleve_id:
                    reply = f" Bien sûr ! Pour envoyer le bulletin de l'élève **{st.session_state.dernier_eleve_id}**, quel est l'email du parent ?"
                    st.session_state.attente_email = True
                elif not ids_trouves:
                    reply = appeler_claude(prompt)
                elif len(ids_trouves) == 1:
                    id_eleve = ids_trouves[0]
                    donnees  = interroger_api_eleves(id_eleve)
                    if "error" in donnees:
                        reply = donnees["error"]
                    else:
                        contexte = formater_donnees_eleve(donnees, id_eleve)
                        reply = appeler_claude(
                            f"Voici les données de l'élève :\n{contexte}\n\nQuestion posée : {prompt}\n\n"
                            f"Fais une analyse complète : points forts, points faibles, recommandations concrètes. "
                            f"Utilise des emojis pour structurer. Mentionne naturellement qu'on peut envoyer le bulletin au parent si pertinent."
                        )
                else:
                    id1, id2 = ids_trouves[0], ids_trouves[1]
                    d1, d2   = interroger_api_eleves(id1), interroger_api_eleves(id2)
                    if "error" in d1: reply = d1["error"]
                    elif "error" in d2: reply = d2["error"]
                    else:
                        c1, c2 = formater_donnees_eleve(d1, id1), formater_donnees_eleve(d2, id2)
                        reply  = appeler_claude(f"Compare ces deux élèves :\n\n{c1}\n\n---\n\n{c2}\n\nQuestion : {prompt}")

        st.markdown(reply)

    st.session_state.messages.append({"role": "assistant", "content": reply})
    sauvegarder_conversation_courante()