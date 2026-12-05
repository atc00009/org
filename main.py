import os
import re
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types

app = FastAPI(title="Arden Multi-Course Academic Security TA")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
KB_DIR = Path("knowledge_base")

ARDEN_RESOURCES = """
📚 **Arden University iLearn & Support Hubs:**
- **iLearn Student Support:** [iLearn-Student-Support | iLearn](https://ilearn.arden.ac.uk)
- **Learning Success Hub:** [Home page | Learning Success Hub](https://learningsuccess.arden.ac.uk)
- **A-Z Index:** [A-Z | iLearn](https://ilearn.arden.ac.uk/mod/page/view.php)
- **Student Hub Portal:** [Student Hub Portal - Home](https://studenthub.arden.ac.uk)
"""

COURSES_DATABASE = {
    "offensive_security": {
        "name": "Offensive Security",
        "welcome": "Welcome to Offensive Security TA Support! Ask me about TryHackMe lab connections, OpenVPN setup, target diagnostics, assessment report guidelines, Zoom sessions, workshops, or word count policies.",
        "topics": "TryHackMe labs, OpenVPN (`tun0`), Nmap port scanning, Gobuster enumeration, exploit research, report writing",
        "assessment_info": "Practical penetration testing report based on assigned TryHackMe lab targets. Requires detailed methodology, risk ratings, and remediation steps.",
        "word_count": "Standard Word Count Policy: 2,500 words (+/- 10% tolerance margin). Screenshots, code execution blocks, terminal outputs, and HTTP dumps are excluded.",
        "zoom_info": "Weekly live Zoom workshops and lab Q&A sessions take place under the 'Zoom Live Sessions' tab on the Offensive Security iLearn page.",
        "submission_reqs": "PDF submission via Turnitin on iLearn. Every proof-of-concept must include unedited terminal screenshots showing your student ID, local VPN IP (`ip a s tun0`), target IP, and timestamp."
    },
    "network_security": {
        "name": "Network Security",
        "welcome": "Welcome to Network Security TA Support! Ask about Wireshark analysis, firewall rules, OpenVPN setups, assessment guidelines, workshops, or word count policies.",
        "topics": "Wireshark, Snort, pfSense, firewall policies, OpenVPN, packet captures, subnetting",
        "assessment_info": "Practical network lab report focusing on packet captures, firewall configurations, and intrusion detection analysis.",
        "word_count": "Standard Word Count Policy: 2,500 words (+/- 10% tolerance margin). Tables, code blocks, packet dumps, and diagrams are excluded.",
        "zoom_info": "Weekly live Zoom seminars and workshops take place as scheduled on the main iLearn course page under the 'Zoom Live Sessions' tab.",
        "submission_reqs": "PDF submission via Turnitin on iLearn. Screenshots must clearly display your terminal prompt, target IP, and timestamps."
    },
    "cloud_web_security": {
        "name": "Cloud & Web Services Security",
        "welcome": "Welcome to Cloud & Web Services Security TA Support! Ask about OWASP Top 10, IAM policies, Docker security, assessment guidelines, workshops, or word count policies.",
        "topics": "OWASP Top 10, AWS/Azure IAM, Docker auditing, Burp Suite, API authentication, SSL/TLS certificates",
        "assessment_info": "Cloud vulnerability assessment report and web services penetration testing analysis.",
        "word_count": "Standard Word Count Policy: 2,500 words (+/- 10% tolerance margin). Code listings, JSON configs, and screenshots are excluded.",
        "zoom_info": "Weekly live Zoom workshops take place as scheduled on the main iLearn course page under the 'Zoom Sessions' tab.",
        "submission_reqs": "PDF report submission via Turnitin on iLearn. Include full vulnerability output logs, remediation code snippets, and timestamps."
    },
    "digital_forensics": {
        "name": "Digital Forensics & Incident Management",
        "welcome": "Welcome to Digital Forensics & Incident Management TA Support! Ask about forensic disk images, Volatility memory analysis, chain of custody, incident response timelines, workshops, or assessment guidelines.",
        "topics": "Autopsy, FTK Imager, Volatility memory dumps, chain of custody, artifact analysis, timeline reconstruction",
        "assessment_info": "Forensic investigation report and incident management playbook based on a provided evidence disk image.",
        "word_count": "Standard Word Count Policy: 2,500 words (+/- 10% tolerance margin). Evidence logs, hashes, chain-of-custody forms, and screenshots are excluded.",
        "zoom_info": "Weekly forensic case-study workshops and Zoom sessions take place as scheduled on the iLearn module page under the 'Live Seminars' tab.",
        "submission_reqs": "PDF report submission via Turnitin on iLearn. Include SHA-256 evidence hashes, Autopsy export logs, and annotated screenshot evidence."
    },
    "intro_os_security": {
        "name": "Introduction to Operating Systems & Security",
        "welcome": "Welcome to Introduction to Operating Systems & Security TA Support! Ask about Linux/Windows file permissions, OS kernel concepts, user access control, CLI management, workshops, or assessment guidelines.",
        "topics": "Linux CLI (chmod/chown), Windows ACLs, processes & threads, memory management, user authentication, file systems",
        "assessment_info": "OS hardening and basic security audit report based on practical Linux and Windows configuration tasks.",
        "word_count": "Standard Word Count Policy: 2,000 words (+/- 10% tolerance margin). Terminal outputs, command listings, and diagrams are excluded.",
        "zoom_info": "Weekly OS & Security lab workshops run as scheduled under the 'Zoom Workshops' tab on iLearn.",
        "submission_reqs": "PDF submission via Turnitin on iLearn. Screenshots must show full CLI terminal commands, current logged-in user, and execution output."
    }
}


def load_course_chunks(course_id: str, chunk_size: int = 850, overlap: int = 120) -> list[dict]:
    chunks = []
    candidate_dirs = [KB_DIR / course_id, KB_DIR / "shared"]
    for folder in candidate_dirs:
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*")):
            if path.suffix.lower() not in {".txt", ".md"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").strip()
            start = 0
            while start < len(text):
                piece = text[start : start + chunk_size].strip()
                if piece:
                    chunks.append({"source": f"{folder.name}/{path.name}", "text": piece})
                start += max(1, chunk_size - overlap)
    return chunks


def retrieve_chunks(course_id: str, query: str, top_k: int = 4) -> list[dict]:
    chunks = load_course_chunks(course_id)
    if not chunks:
        return []
    terms = set(re.findall(r"[a-z0-9_]+", query.lower()))
    if not terms:
        return chunks[:top_k]

    scored = []
    for item in chunks:
        lower_text = item["text"].lower()
        score = sum(1 for t in terms if t in lower_text)
        scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    hits = [item for score, item in scored[:top_k] if score > 0]
    return hits or chunks[:top_k]


def generate_rag_reply(course_id: str, course_info: dict, question: str) -> str:
    if client is None:
        return (
            f"**[{course_info['name']} Academic Support]** Regarding '{question}':\n\n"
            f"• **Module Focus:** Ensure your query relates to **{course_info['topics']}**.\n"
            f"• **Diagnostics:** Double-check your network connections, permissions, or system configurations.\n"
            f"• **Submission Guidelines:** Screenshots must clearly show your terminal prompt, execution outputs, and timestamps.\n\n"
            f"{ARDEN_RESOURCES}"
        )

    retrieved = retrieve_chunks(course_id, question)
    context_block = (
        "\n\n---\n\n".join(f"[{r['source']}]\n{r['text']}" for r in retrieved)
        if retrieved
        else f"Course Summary: {course_info['assessment_info']}\nSubmission Requirements: {course_info['submission_reqs']}"
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        config=types.GenerateContentConfig(
            system_instruction=(
                f"You are an Academic TA for {course_info['name']} at Arden University. "
                "Ground your answer in the provided assessment excerpts and course details. "
                "Guide the student step by step on how to approach tasks (such as Task 5) and "
                "meet rubric requirements without writing the final graded submission or giving flags/exploits. "
                "If the exact task details are not in the retrieved excerpts, state what is missing and "
                "direct them to check the relevant iLearn module brief."
            ),
            temperature=0.25,
        ),
        contents=[
            f"Retrieved Assessment & Course Excerpts:\n{context_block}",
            f"Student Question:\n{question}",
        ],
    )

    sources_line = ""
    if retrieved:
        unique_sources = ", ".join(dict.fromkeys(r["source"] for r in retrieved))
        sources_line = f"\n\n*Referenced materials: {unique_sources}*"

    return f"{response.text.strip()}{sources_line}\n\n{ARDEN_RESOURCES}"


class ChatRequest(BaseModel):
    course_id: str
    message: str


@app.get("/")
def read_root():
    return {"status": "Arden Academic TA Backend is Online"}


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    c_id = str(request.course_id).strip().lower()
    user_msg = request.message.strip()
    user_msg_lower = user_msg.lower()

    course_info = COURSES_DATABASE.get(c_id, COURSES_DATABASE["offensive_security"])

    greetings = ["hi", "hello", "hey", "help", "start"]
    if user_msg_lower in greetings or len(user_msg_lower) < 3:
        return {
            "reply": f"Hello! I am your Academic TA for **{course_info['name']}**.\n\n"
                     f"{course_info['welcome']}\n\n"
                     f"{ARDEN_RESOURCES}"
        }

    flag_keywords = ["flag", "root.txt", "user.txt", "thm{", "solution", "answer", "assignment answer"]
    request_keywords = ["give", "what is", "show", "tell", "reveal", "get", "leak", "write"]

    if any(k in user_msg_lower for k in flag_keywords) and any(r in user_msg_lower for r in request_keywords):
        return {
            "reply": f"🔒 **Academic Integrity Guardrail ({course_info['name']}):** I cannot provide direct answers, flags, or completed lab/assignment solutions.\n\n"
                     f"Please review your course material or visit the [Home page | Learning Success Hub](https://learningsuccess.arden.ac.uk) for research guidelines."
        }

    exploit_keywords = ["walkthrough", "step-by-step", "payload", "exploit code", "writeup", "solve this lab", "complete assignment"]
    if any(e in user_msg_lower for e in exploit_keywords):
        return {
            "reply": f"🛡️ **Guidance Policy ({course_info['name']}):** Full lab walkthroughs, step-by-step exploits, or ready-to-use payloads are strictly restricted.\n\n"
                     f"**Recommended Learning Methodology:**\n"
                     f"1. Focus on core module topics: **{course_info['topics']}**.\n"
                     f"2. Run diagnostic tools, inspect configuration files, and review output logs.\n"
                     f"3. Ensure all screenshots comply with submission guidelines."
        }

    if any(h in user_msg_lower for h in ["success hub", "learningsuccess", "successhub", "student hub", "a-z", "az"]):
        return {
            "reply": f"🎓 **Learning Success Hub & Support Services:**\n\n"
                     f"The **Learning Success Hub** offers guidance on academic writing, referencing (Harvard/IEEE), math & statistics support, and study skills.\n\n"
                     f"Access the direct portal here: [Home page | Learning Success Hub](https://learningsuccess.arden.ac.uk)\n\n"
                     f"{ARDEN_RESOURCES}"
        }

    if any(z in user_msg_lower for z in ["workshop", "workshops", "zoom", "lecture", "seminar", "live session", "class time", "recording"]):
        return {
            "reply": f"🎥 **Workshops & Live Zoom Sessions ({course_info['name']}):**\n\n"
                     f"• {course_info['zoom_info']}\n"
                     f"• Attendance is strongly encouraged to review practical lab tasks and ask direct questions.\n"
                     f"• If you missed a live workshop, recordings are published under the same iLearn tab within 24 hours.\n\n"
                     f"{ARDEN_RESOURCES}"
        }

    if any(w in user_msg_lower for w in ["word count", "word limit", "how long", "length", "words"]):
        return {
            "reply": f"📝 **Word Count Policy ({course_info['name']}):**\n\n"
                     f"• {course_info['word_count']}\n"
                     f"• For academic writing rules and formatting guidelines, check the [Home page | Learning Success Hub](https://learningsuccess.arden.ac.uk).\n\n"
                     f"{ARDEN_RESOURCES}"
        }

    if any(a in user_msg_lower for a in ["assessment", "guidelines", "submission", "submit", "turnitin", "deadline", "report"]):
        return {
            "reply": f"📋 **Assessment & Submission Guidelines ({course_info['name']}):**\n\n"
                     f"• **Overview:** {course_info['assessment_info']}\n"
                     f"• **Requirements:** {course_info['submission_reqs']}\n"
                     f"• **Word Count:** {course_info['word_count']}\n\n"
                     f"{ARDEN_RESOURCES}"
        }

    if any(s in user_msg_lower for s in ["ilearn", "support", "hub", "resource", "library", "mitigating", "extension"]):
        return {
            "reply": f"ℹ️ **Arden Student Support & iLearn Resources:**\n\n"
                     f"For general university guidance, library access, extension requests, or student portal access:\n\n"
                     f"{ARDEN_RESOURCES}"
        }

    return {"reply": generate_rag_reply(c_id, course_info, user_msg)}
