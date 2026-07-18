import { useState, useRef, useEffect, useCallback } from "react";

const API = process.env.REACT_APP_API_URL || "http://localhost:8000/api";

// ── THEME ─────────────────────────────────────────────────────────────────────
const T = {
  bg:        "#0A0F1E",
  surface:   "#111827",
  card:      "#1A2235",
  border:    "#1E2D45",
  accent:    "#3B82F6",
  accentDim: "#1D4ED8",
  teal:      "#06B6D4",
  green:     "#10B981",
  amber:     "#F59E0B",
  red:       "#EF4444",
  text:      "#F1F5F9",
  muted:     "#64748B",
  subtext:   "#94A3B8",
};

// ── TRANSLATIONS ───────────────────────────────────────────────────────────────
const L = {
  fr: {
    title: "SIB · Chatbot RH", subtitle: "Votre assistant RH intelligent",
    matLabel: "Matricule", pwdLabel: "Mot de passe", loginBtn: "Connexion",
    loggingIn: "Connexion...",
    err_mat: "Matricule introuvable", err_pwd: "Mot de passe incorrect",
    err_net: "Connexion impossible — vérifiez que le backend est démarré.",
    demoAccounts: "Comptes démo (mdp: 1234)",
    demoList: ["EMP-2024-001","EMP-2024-002","EMP-2024-003","EMP-2024-004","EMP-2024-005"],
    placeholder: "Posez votre question RH...", sending: "En cours...",
    welcome: p => `Bonjour ${p} ! Je suis votre assistant RH. Interrogez-moi sur vos congés, salaire, affectation, contrat ou véhicule.`,
    shortcuts: ["📅 Congés","💰 Salaire","📍 Affectation","📄 Contrat","🚗 Véhicule","👤 Profil"],
    shortcutQ: ["Combien de jours de congé me restent ?","Quel est mon salaire ?","Où suis-je affecté ?","Mon contrat de travail ?","Mon véhicule de service ?","Mon profil employé"],
    logout: "Déconnexion", lang: "AR",
    intentLabel: { LEAVE:"Congés", SALARY:"Salaire", ASSIGNMENT:"Affectation", CONTRACT:"Contrat", LOGISTICS:"Véhicule", PROFILE:"Profil", GENERAL:"Général" },
    days: "j", acquired: "Acquis", taken: "Pris", planned: "Planifié", available: "Disponible",
    base: "Base", payment: "Versement", lastPay: "Dernier virement", total: "Total brut",
    code: "Mission", client: "Client", city: "Ville", from: "Du", to: "Au",
    type: "Type", start: "Début", end: "Fin", status: "Statut", dept: "Département",
    vehicle: "Véhicule", plate: "Plaque", license: "Permis", inspection: "Visite tech.",
    confidence: "Confiance", method: "Méthode",
    noHistory: "Aucun historique",
    history: "Historique",
  },
  ar: {
    title: "SIB · بوت الموارد البشرية", subtitle: "مساعدك الذكي في الموارد البشرية",
    matLabel: "رقم الموظف", pwdLabel: "كلمة المرور", loginBtn: "دخول",
    loggingIn: "جاري...",
    err_mat: "الرقم الوظيفي غير موجود", err_pwd: "كلمة المرور خاطئة",
    err_net: "تعذر الاتصال بالخادم.",
    demoAccounts: "حسابات تجريبية (كلمة السر: 1234)",
    demoList: ["EMP-2024-001","EMP-2024-002","EMP-2024-003","EMP-2024-004","EMP-2024-005"],
    placeholder: "اكتب سؤالك...", sending: "جاري المعالجة...",
    welcome: p => `مرحباً ${p}! اسألني عن إجازاتك أو راتبك أو مهمتك أو عقدك.`,
    shortcuts: ["📅 إجازاتي","💰 راتبي","📍 مهمتي","📄 عقدي","🚗 سيارتي","👤 ملفي"],
    shortcutQ: ["كم يوم إجازة تبقى لي؟","ما هو راتبي؟","أين أنا معين؟","متى ينتهي عقدي؟","ما هي سيارتي؟","ما هي معلوماتي الشخصية؟"],
    logout: "خروج", lang: "FR",
    intentLabel: { LEAVE:"إجازة", SALARY:"راتب", ASSIGNMENT:"مهمة", CONTRACT:"عقد", LOGISTICS:"سيارة", PROFILE:"الملف", GENERAL:"عام" },
    days: "ي", acquired: "المستحقة", taken: "المأخوذة", planned: "المخططة", available: "المتاحة",
    base: "الأساسي", payment: "يوم الصرف", lastPay: "آخر تحويل", total: "الإجمالي",
    code: "المهمة", client: "العميل", city: "المدينة", from: "من", to: "إلى",
    type: "النوع", start: "البداية", end: "النهاية", status: "الحالة", dept: "القسم",
    vehicle: "السيارة", plate: "اللوحة", license: "رخصة", inspection: "معاينة",
    confidence: "الثقة", method: "الطريقة",
    noHistory: "لا يوجد سجل",
    history: "السجل",
  }
};

// ── DATA CARD ──────────────────────────────────────────────────────────────────
function DataCard({ intent, hrData, lang }) {
  const t = L[lang];
  if (!hrData) return null;
  const isAr = lang === "ar";

  const cardStyle = {
    background:    T.card,
    border:        `1px solid ${T.border}`,
    borderRadius:  12,
    padding:       "14px 16px",
    marginTop:     10,
    fontSize:      13,
    direction:     isAr ? "rtl" : "ltr",
    color:         T.text,
  };
  const Row = ({ label, value, highlight }) => (
    <div style={{ display:"flex", justifyContent:"space-between", padding:"5px 0",
                  borderBottom:`1px solid ${T.border}` }}>
      <span style={{ color:T.muted }}>{label}</span>
      <span style={{ fontWeight:600, color: highlight ? T.accent : T.text }}>{value}</span>
    </div>
  );

  if (intent === "LEAVE") {
    const dispo = hrData.total - hrData.pris - hrData.planifie;
    return (
      <div style={cardStyle}>
        <div style={{ fontSize:10, color:T.teal, fontWeight:700, textTransform:"uppercase",
                      letterSpacing:"0.1em", marginBottom:10 }}>📅 {t.intentLabel.LEAVE}</div>
        <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:"8px 16px" }}>
          {[
            { l: t.acquired, v:`${hrData.total} ${t.days}` },
            { l: t.taken,    v:`${hrData.pris} ${t.days}` },
            { l: t.planned,  v:`${hrData.planifie} ${t.days}` },
            { l: t.available,v:`${dispo} ${t.days}`, h:true },
          ].map(({ l, v, h }) => (
            <div key={l} style={{ background: h ? `${T.accent}20` : T.surface,
                                  borderRadius:8, padding:"8px 10px",
                                  border: h ? `1px solid ${T.accent}40` : `1px solid ${T.border}` }}>
              <div style={{ fontSize:10, color:T.muted, marginBottom:2 }}>{l}</div>
              <div style={{ fontWeight:700, color: h ? T.accent : T.text, fontSize:15 }}>{v}</div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (intent === "SALARY") {
    const total = hrData.base + (hrData.primes||[]).reduce((s,p)=>s+p.montant,0);
    return (
      <div style={cardStyle}>
        <div style={{ fontSize:10, color:T.green, fontWeight:700, textTransform:"uppercase",
                      letterSpacing:"0.1em", marginBottom:10 }}>💰 {t.intentLabel.SALARY}</div>
        <Row label={t.base}    value={`${hrData.base?.toLocaleString()} MAD`} />
        {(hrData.primes||[]).map(p=>(
          <Row key={p.libelle} label={p.libelle} value={`${p.montant?.toLocaleString()} MAD`} />
        ))}
        <Row label={t.total}   value={`${total?.toLocaleString()} MAD`} highlight />
        <Row label={t.payment} value={`Le ${hrData.jour_versement}`} />
        {hrData.dernier_versement && (
          <Row label={t.lastPay} value={hrData.dernier_versement} />
        )}
      </div>
    );
  }

  if (intent === "ASSIGNMENT") {
    return (
      <div style={cardStyle}>
        <div style={{ fontSize:10, color:T.amber, fontWeight:700, textTransform:"uppercase",
                      letterSpacing:"0.1em", marginBottom:10 }}>📍 {t.intentLabel.ASSIGNMENT}</div>
        <Row label={t.code}   value={hrData.code} highlight />
        <Row label={t.client} value={hrData.client} />
        <Row label={t.city}   value={hrData.ville} />
        <Row label={t.from}   value={hrData.date_debut} />
        <Row label={t.to}     value={hrData.date_fin || "—"} />
        <Row label={t.status} value={hrData.statut} />
      </div>
    );
  }

  if (intent === "CONTRACT") {
    return (
      <div style={cardStyle}>
        <div style={{ fontSize:10, color:T.teal, fontWeight:700, textTransform:"uppercase",
                      letterSpacing:"0.1em", marginBottom:10 }}>📄 {t.intentLabel.CONTRACT}</div>
        <Row label={t.type}   value={hrData.type} highlight />
        <Row label={t.dept}   value={hrData.departement} />
        <Row label={t.start}  value={hrData.date_debut} />
        <Row label={t.end}    value={hrData.date_fin || "—"} />
        <Row label={t.status} value={hrData.statut} />
      </div>
    );
  }

  if (intent === "LOGISTICS") {
    if (!hrData.vehicule) return null;
    return (
      <div style={cardStyle}>
        <div style={{ fontSize:10, color:T.amber, fontWeight:700, textTransform:"uppercase",
                      letterSpacing:"0.1em", marginBottom:10 }}>🚗 {t.intentLabel.LOGISTICS}</div>
        <Row label={t.vehicle}    value={hrData.vehicule} highlight />
        <Row label={t.plate}      value={hrData.immatriculation} />
        <Row label={t.license}    value={hrData.permis_expiry || "—"} />
        <Row label={t.inspection} value={hrData.visite_expiry || "—"} />
        {hrData.carte_carburant && (
          <Row label="Carburant" value={hrData.carte_carburant} />
        )}
      </div>
    );
  }

  return null;
}

// ── CONFIDENCE BAR ─────────────────────────────────────────────────────────────
function ConfidenceBar({ confidence, method, lang }) {
  const t = L[lang];
  const pct = Math.round(confidence * 100);
  const color = pct >= 80 ? T.green : pct >= 60 ? T.amber : T.red;
  return (
    <div style={{ display:"flex", alignItems:"center", gap:8, marginTop:6, fontSize:11 }}>
      <span style={{ color:T.muted }}>{t.confidence}:</span>
      <div style={{ flex:1, height:4, background:T.border, borderRadius:2 }}>
        <div style={{ width:`${pct}%`, height:"100%", background:color,
                      borderRadius:2, transition:"width 0.5s ease" }} />
      </div>
      <span style={{ color, fontWeight:600, minWidth:32 }}>{pct}%</span>
      <span style={{ color:T.muted, fontStyle:"italic" }}>({method})</span>
    </div>
  );
}

// ── MESSAGE BUBBLE ─────────────────────────────────────────────────────────────
function MessageBubble({ msg, lang }) {
  const isUser = msg.role === "user";
  const isAr   = lang === "ar";

  return (
    <div style={{
      display: "flex",
      justifyContent: isUser ? "flex-end" : "flex-start",
      marginBottom: 16,
      direction: isAr ? "rtl" : "ltr",
    }}>
      {!isUser && (
        <div style={{
          width:36, height:36, borderRadius:"50%",
          background:`linear-gradient(135deg, ${T.accent}, ${T.teal})`,
          display:"flex", alignItems:"center", justifyContent:"center",
          fontSize:16, flexShrink:0,
          marginRight: isAr ? 0 : 10,
          marginLeft:  isAr ? 10 : 0,
        }}>🤖</div>
      )}
      <div style={{ maxWidth:"78%", minWidth:60 }}>
        <div style={{
          background:    isUser ? `linear-gradient(135deg, ${T.accent}, ${T.accentDim})` : T.card,
          color:         T.text,
          padding:       "12px 16px",
          borderRadius:  isUser
            ? (isAr ? "18px 4px 18px 18px" : "4px 18px 18px 18px")
            : (isAr ? "4px 18px 18px 18px" : "18px 4px 18px 18px"),
          fontSize:      14,
          lineHeight:    1.55,
          border:        isUser ? "none" : `1px solid ${T.border}`,
          boxShadow:     isUser ? `0 4px 16px ${T.accent}30` : "none",
          direction:     isAr ? "rtl" : "ltr",
        }}>
          {msg.text}
        </div>
        {msg.hrData && !isUser && (
          <DataCard intent={msg.intent} hrData={msg.hrData} lang={lang} />
        )}
        {!isUser && msg.confidence !== undefined && (
          <ConfidenceBar confidence={msg.confidence} method={msg.method} lang={lang} />
        )}
      </div>
      {isUser && (
        <div style={{
          width:36, height:36, borderRadius:"50%",
          background: `linear-gradient(135deg, ${T.teal}, ${T.green})`,
          display:"flex", alignItems:"center", justifyContent:"center",
          fontSize:16, flexShrink:0,
          marginLeft: isAr ? 0 : 10,
          marginRight: isAr ? 10 : 0,
        }}>👤</div>
      )}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════════════════
//  MAIN APP
// ══════════════════════════════════════════════════════════════════════════════
export default function App() {
  const [lang, setLang] = useState("fr");
  const [screen, setScreen]   = useState("login"); // login | chat
  const [token, setToken]     = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [employee, setEmployee]   = useState(null);

  // Login form
  const [matricule, setMatricule] = useState("");
  const [password,  setPassword]  = useState("");
  const [loginErr,  setLoginErr]  = useState("");
  const [logging,   setLogging]   = useState(false);

  // Chat
  const [messages, setMessages]   = useState([]);
  const [input,    setInput]       = useState("");
  const [loading,  setLoading]     = useState(false);

  const bottomRef = useRef(null);
  const t = L[lang];
  const isAr = lang === "ar";

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior:"smooth" });
  }, [messages]);

  // ── LOGIN ──────────────────────────────────────────────────────────────────
  const handleLogin = async () => {
    setLoginErr("");
    setLogging(true);
    try {
      const res = await fetch(`${API}/login`, {
        method: "POST",
        headers: { "Content-Type":"application/json" },
        body: JSON.stringify({ matricule: matricule.trim().toUpperCase(), password }),
      });
      const data = await res.json();
      if (!res.ok) {
        setLoginErr(data.detail || "Erreur");
        setLogging(false);
        return;
      }
      setToken(data.token);
      setEmployee(data.employee);
      setSessionId(data.session_id || data.employee.matricule);
      setMessages([{
        role: "bot",
        text: t.welcome(data.employee.prenom),
        id:   Date.now(),
      }]);
      setScreen("chat");
    } catch {
      setLoginErr(t.err_net);
    }
    setLogging(false);
  };

  // ── SEND ───────────────────────────────────────────────────────────────────
  const sendMessage = useCallback(async (text) => {
    const q = (text || input).trim();
    if (!q || loading) return;
    setInput("");
    setMessages(prev => [...prev, { role:"user", text:q, id:Date.now() }]);
    setLoading(true);

    const botId = Date.now();
    setMessages(prev => [...prev, { role:"bot", text:"", intent:"GENERAL", id:botId }]);

    try {
      const res = await fetch(`${API}/chat/v2/stream`, {
        method: "POST",
        headers: {
          "Content-Type":"application/json",
          "Authorization":`Bearer ${token}`,
        },
        body: JSON.stringify({ message:q }),
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || `HTTP ${res.status}`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let fullText = "";
      let intent = "GENERAL";
      let hrData = null;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split("\n");
        buffer = lines.pop();

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            var eventType = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            const payload = JSON.parse(line.slice(6));
            if (eventType === "intent") {
              const intentMap = { leave_balance:"LEAVE", leave_request:"LEAVE", payroll:"SALARY",
                                  assignment:"ASSIGNMENT", contract:"CONTRACT", logistics:"LOGISTICS",
                                  profile:"PROFILE", greet:"GENERAL", small_talk:"GENERAL",
                                  policy_question:"GENERAL", procedure:"GENERAL", faq:"GENERAL" };
              intent = intentMap[payload.intent] || "GENERAL";
            } else if (eventType === "hrdata") {
              hrData = payload;
            } else if (eventType === "chunk") {
              fullText += payload.text;
              setMessages(prev => prev.map(m =>
                m.id === botId ? { ...m, text: fullText } : m
              ));
            } else if (eventType === "done") {
              fullText = payload.text || fullText;
              setMessages(prev => prev.map(m =>
                m.id === botId ? { ...m, text: fullText, intent, hrData } : m
              ));
            }
          }
        }
      }
    } catch (e) {
      setMessages(prev => prev.map(m =>
        m.id === botId ? { ...m, text: `⚠️ ${e.message || t.err_net}` } : m
      ));
    }
    setLoading(false);
  }, [input, loading, token, lang, sessionId, t.err_net]);

  // ── LOGOUT ─────────────────────────────────────────────────────────────────
  const handleLogout = () => {
    setToken(null); setEmployee(null); setMessages([]);
    setMatricule(""); setPassword(""); setScreen("login");
  };

  // ── TOGGLE LANG ────────────────────────────────────────────────────────────
  const toggleLang = () => setLang(l => l === "fr" ? "ar" : "fr");

  // ══════════════════════════════════════════════════════════════════════════
  //  LOGIN SCREEN
  // ══════════════════════════════════════════════════════════════════════════
  if (screen === "login") {
    return (
      <div style={{
        minHeight:"100vh", background:T.bg,
        display:"flex", flexDirection:"column",
        alignItems:"center", justifyContent:"center",
        fontFamily:"'Segoe UI', system-ui, sans-serif",
        padding:20,
      }}>
        {/* Background glow */}
        <div style={{
          position:"fixed", top:0, left:0, right:0, bottom:0,
          background:`radial-gradient(ellipse at 50% 10%, ${T.accent}15, transparent 60%)`,
          pointerEvents:"none",
        }} />

        <div style={{ textAlign:"center", marginBottom:32, zIndex:1 }}>
          <div style={{
            width:72, height:72, borderRadius:20,
            background:`linear-gradient(135deg, ${T.accent}, ${T.teal})`,
            display:"flex", alignItems:"center", justifyContent:"center",
            fontSize:32, margin:"0 auto 16px",
            boxShadow:`0 8px 32px ${T.accent}40`,
          }}>🤖</div>
          <h1 style={{ color:T.text, margin:0, fontSize:24, fontWeight:700 }}>{t.title}</h1>
          <p style={{ color:T.muted, margin:"6px 0 0", fontSize:14 }}>{t.subtitle}</p>
        </div>

        <div style={{
          background:T.surface, border:`1px solid ${T.border}`,
          borderRadius:16, padding:"28px 32px", width:"100%", maxWidth:400,
          zIndex:1, boxShadow:`0 20px 60px rgba(0,0,0,0.5)`,
        }}>
          <div style={{ marginBottom:16 }}>
            <label style={{ display:"block", color:T.subtext, fontSize:12,
                            fontWeight:600, marginBottom:6, textTransform:"uppercase",
                            letterSpacing:"0.05em" }}>{t.matLabel}</label>
            <input
              value={matricule}
              onChange={e => { setMatricule(e.target.value.toUpperCase()); setLoginErr(""); }}
              onKeyDown={e => e.key === "Enter" && handleLogin()}
              placeholder="EMP-2024-001"
              style={{
                width:"100%", padding:"11px 14px", borderRadius:10,
                background:T.card, border:`1px solid ${loginErr ? T.red : T.border}`,
                color:T.text, fontSize:14, boxSizing:"border-box",
                outline:"none",
              }}
            />
          </div>
          <div style={{ marginBottom:20 }}>
            <label style={{ display:"block", color:T.subtext, fontSize:12,
                            fontWeight:600, marginBottom:6, textTransform:"uppercase",
                            letterSpacing:"0.05em" }}>{t.pwdLabel}</label>
            <input
              type="password" value={password}
              onChange={e => { setPassword(e.target.value); setLoginErr(""); }}
              onKeyDown={e => e.key === "Enter" && handleLogin()}
              placeholder="••••••"
              style={{
                width:"100%", padding:"11px 14px", borderRadius:10,
                background:T.card, border:`1px solid ${loginErr ? T.red : T.border}`,
                color:T.text, fontSize:14, boxSizing:"border-box", outline:"none",
              }}
            />
          </div>
          {loginErr && (
            <div style={{ color:T.red, fontSize:13, marginBottom:12,
                          padding:"8px 12px", background:`${T.red}15`,
                          borderRadius:8, border:`1px solid ${T.red}30` }}>
              ⚠️ {loginErr}
            </div>
          )}
          <button
            onClick={handleLogin} disabled={logging || !matricule || !password}
            style={{
              width:"100%", padding:"12px", borderRadius:10, border:"none",
              background: (logging || !matricule || !password)
                ? T.border
                : `linear-gradient(135deg, ${T.accent}, ${T.accentDim})`,
              color:T.text, fontSize:15, fontWeight:700, cursor:"pointer",
              boxShadow: (logging || !matricule || !password) ? "none" : `0 4px 16px ${T.accent}40`,
              transition:"all 0.2s",
            }}
          >
            {logging ? t.loggingIn : t.loginBtn}
          </button>

          <div style={{ marginTop:20, borderTop:`1px solid ${T.border}`, paddingTop:16 }}>
            <p style={{ color:T.muted, fontSize:11, textAlign:"center", marginBottom:10 }}>
              {t.demoAccounts}
            </p>
            <div style={{ display:"flex", flexWrap:"wrap", gap:6, justifyContent:"center" }}>
              {t.demoList.map(m => (
                <button key={m} onClick={() => setMatricule(m)} style={{
                  padding:"4px 10px", borderRadius:20,
                  background:T.card, border:`1px solid ${T.border}`,
                  color:T.subtext, fontSize:11, cursor:"pointer",
                }}>{m}</button>
              ))}
            </div>
          </div>

          <div style={{ textAlign:"center", marginTop:16 }}>
            <button onClick={toggleLang} style={{
              background:"none", border:`1px solid ${T.border}`, borderRadius:8,
              color:T.muted, fontSize:12, padding:"5px 14px", cursor:"pointer",
            }}>{t.lang}</button>
          </div>
        </div>
      </div>
    );
  }

  // ══════════════════════════════════════════════════════════════════════════
  //  CHAT SCREEN
  // ══════════════════════════════════════════════════════════════════════════
  return (
    <div style={{
      minHeight:"100vh", background:T.bg,
      display:"flex", flexDirection:"column",
      fontFamily:"'Segoe UI', system-ui, sans-serif",
      direction: isAr ? "rtl" : "ltr",
    }}>
      {/* Header */}
      <div style={{
        background:T.surface, borderBottom:`1px solid ${T.border}`,
        padding:"14px 20px",
        display:"flex", alignItems:"center", justifyContent:"space-between",
        position:"sticky", top:0, zIndex:100,
        boxShadow:`0 2px 20px rgba(0,0,0,0.3)`,
      }}>
        <div style={{ display:"flex", alignItems:"center", gap:12 }}>
          <div style={{
            width:40, height:40, borderRadius:12,
            background:`linear-gradient(135deg, ${T.accent}, ${T.teal})`,
            display:"flex", alignItems:"center", justifyContent:"center", fontSize:20,
          }}>🤖</div>
          <div>
            <div style={{ fontWeight:700, color:T.text, fontSize:15 }}>{t.title}</div>
            <div style={{ fontSize:11, color:T.green, display:"flex", alignItems:"center", gap:5 }}>
              <span style={{ width:6, height:6, borderRadius:"50%", background:T.green,
                             display:"inline-block" }} />
              {employee?.prenom} {employee?.nom} · {employee?.poste}
            </div>
          </div>
        </div>
        <div style={{ display:"flex", gap:8 }}>
          <button onClick={toggleLang} style={{
            padding:"6px 14px", borderRadius:8, background:T.card,
            border:`1px solid ${T.border}`, color:T.subtext, fontSize:12, cursor:"pointer",
          }}>{t.lang}</button>
          <button onClick={handleLogout} style={{
            padding:"6px 14px", borderRadius:8,
            background:`${T.red}20`, border:`1px solid ${T.red}40`,
            color:T.red, fontSize:12, cursor:"pointer", fontWeight:600,
          }}>{t.logout}</button>
        </div>
      </div>

      {/* Messages */}
      <div style={{ flex:1, overflowY:"auto", padding:"20px", maxWidth:800, margin:"0 auto", width:"100%" }}>
        {messages.map(msg => (
          <MessageBubble key={msg.id} msg={msg} lang={lang} />
        ))}
        {loading && (
          <div style={{ display:"flex", alignItems:"center", gap:10, padding:"10px 0" }}>
            <div style={{
              width:36, height:36, borderRadius:"50%",
              background:`linear-gradient(135deg, ${T.accent}, ${T.teal})`,
              display:"flex", alignItems:"center", justifyContent:"center", fontSize:16,
            }}>🤖</div>
            <div style={{ display:"flex", gap:5 }}>
              {[0,1,2].map(i => (
                <div key={i} style={{
                  width:8, height:8, borderRadius:"50%", background:T.accent,
                  animation:"bounce 1.2s infinite",
                  animationDelay:`${i*0.2}s`,
                }} />
              ))}
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Shortcuts */}
      <div style={{
        padding:"10px 20px", overflowX:"auto", display:"flex", gap:8,
        borderTop:`1px solid ${T.border}`,
        background:T.surface,
        flexDirection: isAr ? "row-reverse" : "row",
      }}>
        {t.shortcuts.map((s,i) => (
          <button key={s} onClick={() => sendMessage(t.shortcutQ[i])}
            style={{
              flexShrink:0, padding:"6px 14px", borderRadius:20,
              background:T.card, border:`1px solid ${T.border}`,
              color:T.subtext, fontSize:12, cursor:"pointer", whiteSpace:"nowrap",
              transition:"all 0.15s",
            }}
            onMouseEnter={e => { e.target.style.borderColor=T.accent; e.target.style.color=T.text; }}
            onMouseLeave={e => { e.target.style.borderColor=T.border; e.target.style.color=T.subtext; }}
          >{s}</button>
        ))}
      </div>

      {/* Input */}
      <div style={{
        padding:"16px 20px", background:T.surface,
        borderTop:`1px solid ${T.border}`,
        display:"flex", gap:10, alignItems:"center",
        maxWidth:800, margin:"0 auto", width:"100%", boxSizing:"border-box",
        flexDirection: isAr ? "row-reverse" : "row",
      }}>
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === "Enter" && !e.shiftKey && sendMessage()}
          placeholder={loading ? t.sending : t.placeholder}
          disabled={loading}
          style={{
            flex:1, padding:"12px 16px", borderRadius:12,
            background:T.card, border:`1px solid ${T.border}`,
            color:T.text, fontSize:14, outline:"none",
            direction: isAr ? "rtl" : "ltr",
          }}
        />
        <button
          onClick={() => sendMessage()} disabled={loading || !input.trim()}
          style={{
            padding:"12px 20px", borderRadius:12, border:"none",
            background: (loading || !input.trim())
              ? T.border
              : `linear-gradient(135deg, ${T.accent}, ${T.accentDim})`,
            color:T.text, fontSize:18, cursor:"pointer",
            boxShadow: (!loading && input.trim()) ? `0 4px 12px ${T.accent}40` : "none",
            transition:"all 0.2s",
          }}
        >➤</button>
      </div>

      <style>{`
        @keyframes bounce {
          0%,80%,100% { transform: translateY(0); }
          40%          { transform: translateY(-8px); }
        }
        * { box-sizing: border-box; }
        ::-webkit-scrollbar { width:6px; }
        ::-webkit-scrollbar-track { background:${T.bg}; }
        ::-webkit-scrollbar-thumb { background:${T.border}; border-radius:3px; }
        input::placeholder { color:${T.muted}; }
      `}</style>
    </div>
  );
}
