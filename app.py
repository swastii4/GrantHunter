"""
web/app.py — FastAPI web server for GrantHunter.

Routes:
  GET  /           → profile setup page
  POST /profile    → save profile, redirect to matches
  GET  /matches    → show matched scholarships
  GET  /search     → free text search
  GET  /health     → API health check
"""

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware

from matcher.profile import save_profile, load_profile, CATEGORIES, INDIAN_STATES
from matcher.match   import find_matches
from matcher.store   import search_scholarships, count_scholarships

app = FastAPI(title="GrantHunter")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

# ── HTML Templates (inline for single-file simplicity) ────────────────────────

BASE_STYLE = """
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', sans-serif; background: #f0f4f8; color: #1a202c; }
  .navbar { background: #1a365d; color: white; padding: 16px 32px;
            display: flex; align-items: center; gap: 12px; }
  .navbar h1 { font-size: 1.4rem; font-weight: 700; }
  .navbar span { font-size: 0.85rem; opacity: 0.7; }
  .navbar a { color: #90cdf4; text-decoration: none; margin-left: auto;
              font-size: 0.9rem; }
  .container { max-width: 900px; margin: 32px auto; padding: 0 20px; }
  .card { background: white; border-radius: 12px; padding: 28px;
          box-shadow: 0 2px 8px rgba(0,0,0,0.08); margin-bottom: 20px; }
  .card h2 { font-size: 1.15rem; color: #2b6cb0; margin-bottom: 16px; }
  label { display: block; font-size: 0.85rem; font-weight: 600;
          color: #4a5568; margin-bottom: 4px; margin-top: 14px; }
  input, select { width: 100%; padding: 10px 14px; border: 1px solid #cbd5e0;
                  border-radius: 8px; font-size: 0.95rem; background: #f7fafc; }
  input:focus, select:focus { outline: none; border-color: #4299e1;
                               box-shadow: 0 0 0 3px rgba(66,153,225,0.2); }
  .btn { display: inline-block; padding: 11px 28px; background: #2b6cb0;
         color: white; border: none; border-radius: 8px; font-size: 0.95rem;
         font-weight: 600; cursor: pointer; margin-top: 20px;
         text-decoration: none; }
  .btn:hover { background: #2c5282; }
  .btn-sm { padding: 7px 16px; font-size: 0.82rem; margin-top: 0; }
  .btn-green { background: #276749; }
  .btn-green:hover { background: #22543d; }
  .badge { display: inline-block; padding: 3px 10px; border-radius: 20px;
           font-size: 0.75rem; font-weight: 700; }
  .badge-strong { background: #c6f6d5; color: #22543d; }
  .badge-moderate { background: #bee3f8; color: #2c5282; }
  .badge-partial { background: #fefcbf; color: #744210; }
  .badge-central { background: #e9d8fd; color: #553c9a; }
  .badge-state { background: #fed7e2; color: #97266d; }
  .badge-private { background: #feebc8; color: #c05621; }
  .badge-international { background: #b2f5ea; color: #234e52; }
  .scholarship-card { border-left: 4px solid #4299e1; padding: 18px 20px;
                      border-radius: 8px; background: #f7fafc; margin-bottom: 14px; }
  .scholarship-card h3 { font-size: 1rem; color: #1a365d; margin-bottom: 6px; }
  .meta { font-size: 0.82rem; color: #718096; margin-top: 6px; }
  .meta span { margin-right: 14px; }
  .reason { font-size: 0.87rem; color: #4a5568; margin-top: 8px;
            padding: 8px 12px; background: white; border-radius: 6px; }
  .empty { text-align: center; padding: 48px; color: #a0aec0; }
  .search-bar { display: flex; gap: 10px; margin-bottom: 20px; }
  .search-bar input { flex: 1; }
  .stats { display: flex; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }
  .stat-box { background: white; border-radius: 10px; padding: 16px 20px;
              flex: 1; min-width: 140px; text-align: center;
              box-shadow: 0 1px 4px rgba(0,0,0,0.06); }
  .stat-box .num { font-size: 1.8rem; font-weight: 700; color: #2b6cb0; }
  .stat-box .lbl { font-size: 0.78rem; color: #718096; margin-top: 2px; }
  .nav-links { display: flex; gap: 16px; margin-bottom: 24px; }
  .nav-links a { color: #2b6cb0; text-decoration: none; font-weight: 600;
                 font-size: 0.9rem; padding: 7px 16px; border-radius: 8px;
                 background: white; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
  .nav-links a:hover { background: #ebf8ff; }
</style>
"""


def navbar(active=""):
    return f"""
    <div class="navbar">
      <h1>🎓 GrantHunter</h1>
      <span>Find scholarships you actually qualify for</span>
      <a href="/">Profile</a>
    </div>"""


def render_badge(source_type: str):
    classes = {
        "central": "badge-central", "state": "badge-state",
        "private": "badge-private", "international": "badge-international"
    }
    labels = {
        "central": "Central Govt", "state": "State Govt",
        "private": "Private/Corporate", "international": "International"
    }
    cls = classes.get(source_type, "badge-moderate")
    lbl = labels.get(source_type, source_type.title())
    return f'<span class="badge {cls}">{lbl}</span>'


def render_strength_badge(strength: str):
    cls = {"Strong": "badge-strong", "Moderate": "badge-moderate", "Partial": "badge-partial"}
    return f'<span class="badge {cls.get(strength, "badge-moderate")}">{strength} Match</span>'


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def profile_page(request: Request, saved: str = ""):
    profile = load_profile() or {}
    msg = '<p style="color:#276749;font-weight:600;margin-bottom:12px">✅ Profile saved! <a href="/matches">View your matches →</a></p>' if saved else ""

    state_options = "\n".join([
        f'<option value="{s}" {"selected" if profile.get("state") == s else ""}>{s}</option>'
        for s in INDIAN_STATES
    ])
    cat_options = "\n".join([
        f'<option value="{c}" {"selected" if profile.get("category") == c else ""}>{c}</option>'
        for c in CATEGORIES
    ])

    html = f"""<!DOCTYPE html><html><head><title>GrantHunter</title>{BASE_STYLE}</head><body>
    {navbar()}
    <div class="container">
      {msg}
      <div class="card">
        <h2>👤 Your Student Profile</h2>
        <p style="font-size:0.87rem;color:#718096;margin-bottom:8px">
          Fill in your details once — GrantHunter will match you to scholarships you're actually eligible for.
        </p>
        <form method="POST" action="/profile">
          <label>Full Name</label>
          <input name="name" placeholder="e.g. Rahul Sharma" value="{profile.get('name','')}">
          <label>Course / Degree</label>
          <input name="course" placeholder="e.g. B.Tech Computer Science, BA Economics, MBA" value="{profile.get('course','')}">
          <label>Academic Percentage (last exam)</label>
          <input name="percentage" type="number" min="0" max="100" placeholder="e.g. 78" value="{profile.get('percentage','')}">
          <label>Category</label>
          <select name="category">{cat_options}</select>
          <label>State of Residence</label>
          <select name="state">{state_options}</select>
          <label>Annual Family Income (₹)</label>
          <input name="income" type="number" placeholder="e.g. 250000" value="{profile.get('income','')}">
          <button class="btn" type="submit">Save Profile & Find Matches</button>
        </form>
      </div>
    </div></body></html>"""
    return HTMLResponse(html)


@app.post("/profile")
async def save_profile_route(
    name: str = Form(""), course: str = Form(""), percentage: str = Form("0"),
    category: str = Form("General"), state: str = Form(""), income: str = Form("0")
):
    save_profile({
        "name": name, "course": course,
        "percentage": float(percentage or 0),
        "category": category, "state": state,
        "income": float(income or 0),
    })
    return RedirectResponse("/?saved=1", status_code=303)


@app.get("/matches", response_class=HTMLResponse)
async def matches_page():
    profile = load_profile()
    if not profile:
        return RedirectResponse("/")

    matches = find_matches(profile)
    total   = count_scholarships()

    stats_html = f"""
    <div class="stats">
      <div class="stat-box"><div class="num">{total}</div><div class="lbl">Scholarships Indexed</div></div>
      <div class="stat-box"><div class="num">{len(matches)}</div><div class="lbl">Matched for You</div></div>
      <div class="stat-box"><div class="num">{sum(1 for m in matches if m['match_strength']=='Strong')}</div><div class="lbl">Strong Matches</div></div>
    </div>"""

    cards_html = ""
    if not matches:
        cards_html = '<div class="empty"><p>😕 No matches found. Try updating your profile with more details.</p></div>'
    else:
        for m in matches:
            cards_html += f"""
            <div class="scholarship-card">
              <h3>{m['title']}</h3>
              <div style="margin:6px 0;display:flex;gap:8px;flex-wrap:wrap;">
                {render_badge(m['source_type'])}
                {render_strength_badge(m['match_strength'])}
              </div>
              <div class="reason">💡 {m['reason']}</div>
              <div class="meta">
                <span>💰 {m['amount']}</span>
                <span>📅 Deadline: {m['deadline']}</span>
                <span>📍 {m['state']}</span>
              </div>
              <div style="margin-top:12px;">
                <a href="{m['url']}" target="_blank" class="btn btn-sm btn-green">Apply Now →</a>
              </div>
            </div>"""

    html = f"""<!DOCTYPE html><html><head><title>Your Matches — GrantHunter</title>{BASE_STYLE}</head><body>
    {navbar()}
    <div class="container">
      <div class="nav-links">
        <a href="/">✏️ Edit Profile</a>
        <a href="/search">🔍 Search All</a>
      </div>
      <h2 style="margin-bottom:16px;color:#1a365d">
        Scholarships matched for {profile.get('name','you')}
      </h2>
      {stats_html}
      {cards_html}
    </div></body></html>"""
    return HTMLResponse(html)


@app.get("/search", response_class=HTMLResponse)
async def search_page(q: str = ""):
    results_html = ""
    if q:
        results = search_scholarships(q, top_k=10)
        if not results:
            results_html = '<div class="empty"><p>No results found.</p></div>'
        else:
            for doc, score in results:
                meta = doc.metadata
                results_html += f"""
                <div class="scholarship-card">
                  <h3>{meta.get('title','Unknown')}</h3>
                  <div style="margin:6px 0;">{render_badge(meta.get('source_type',''))}</div>
                  <p style="font-size:0.87rem;color:#4a5568;margin-top:8px">
                    {doc.page_content[:250]}...
                  </p>
                  <div class="meta">
                    <span>💰 {meta.get('amount','N/A')}</span>
                    <span>📅 {meta.get('deadline','N/A')}</span>
                  </div>
                  <div style="margin-top:12px;">
                    <a href="{meta.get('url','#')}" target="_blank" class="btn btn-sm btn-green">Apply →</a>
                  </div>
                </div>"""

    html = f"""<!DOCTYPE html><html><head><title>Search — GrantHunter</title>{BASE_STYLE}</head><body>
    {navbar()}
    <div class="container">
      <div class="nav-links">
        <a href="/">✏️ Profile</a>
        <a href="/matches">⭐ My Matches</a>
      </div>
      <div class="card">
        <h2>🔍 Search All Scholarships</h2>
        <form method="GET" action="/search">
          <div class="search-bar">
            <input name="q" placeholder="e.g. engineering girl student Maharashtra" value="{q}">
            <button class="btn" type="submit" style="margin-top:0">Search</button>
          </div>
        </form>
      </div>
      {results_html}
    </div></body></html>"""
    return HTMLResponse(html)


@app.get("/health")
async def health():
    return {"status": "ok", "scholarships_indexed": count_scholarships()}


@app.post("/subscribe")
async def subscribe(request: Request):
    from notifier.push import save_subscription
    data = await request.json()
    save_subscription(data)
    return {"status": "subscribed"}


@app.get("/notifications", response_class=HTMLResponse)
async def notifications_page():
    from notifier.log  import get_all_logs
    from notifier.push import get_vapid_public_key
    logs      = list(reversed(get_all_logs()))
    vapid_key = get_vapid_public_key()

    rows = ""
    if not logs:
        rows = '<div class="empty"><p>No notifications yet. Run the scheduler first.</p></div>'
    else:
        for entry in logs[:50]:
            rows += f"""
            <div class="scholarship-card">
              <h3>{entry.get('title','')}</h3>
              <div style="margin:6px 0">{render_badge(entry.get('source_type',''))} {render_strength_badge(entry.get('match_strength','Moderate'))}</div>
              <div class="reason">💡 {entry.get('reason','')}</div>
              <div class="meta">
                <span>💰 {entry.get('amount','')}</span>
                <span>📅 {entry.get('deadline','')}</span>
                <span>🕐 {entry.get('notified_at','')[:10]}</span>
              </div>
              <a href="{entry.get('url','#')}" target="_blank" class="btn btn-sm btn-green" style="margin-top:12px">Apply →</a>
            </div>"""

    sw_script = ""
    if vapid_key:
        sw_script = f"""<script>
        const VAPID_KEY="{vapid_key}";
        function b64(s){{const p='='.repeat((4-s.length%4)%4);const b=(s+p).replace(/-/g,'+').replace(/_/g,'/');const r=atob(b);const o=new Uint8Array(r.length);for(let i=0;i<r.length;i++)o[i]=r.charCodeAt(i);return o;}}
        async function enablePush(){{
          if(!('serviceWorker'in navigator)){{alert('Not supported');return;}}
          const reg=await navigator.serviceWorker.register('/sw.js');
          const p=await Notification.requestPermission();
          if(p!=='granted'){{alert('Denied');return;}}
          const sub=await reg.pushManager.subscribe({{userVisibleOnly:true,applicationServerKey:b64(VAPID_KEY)}});
          await fetch('/subscribe',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(sub.toJSON())}});
          alert('Push notifications enabled!');
        }}
        </script>"""

    btn = "<button onclick='enablePush()' class='btn btn-sm'>🔔 Enable Browser Alerts</button>" if vapid_key else ""

    html = f"""<!DOCTYPE html><html><head><title>Notifications — GrantHunter</title>{BASE_STYLE}</head><body>
    {navbar()}{sw_script}
    <div class="container">
      <div class="nav-links"><a href="/">✏️ Profile</a><a href="/matches">⭐ Matches</a><a href="/search">🔍 Search</a></div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:20px;">
        <h2 style="color:#1a365d">🔔 Notification History ({len(logs)})</h2>{btn}
      </div>
      {rows}
    </div></body></html>"""
    return HTMLResponse(html)


@app.get("/sw.js")
async def service_worker():
    from fastapi.responses import Response
    js="""self.addEventListener('push',function(e){const d=e.data?e.data.json():{};e.waitUntil(self.registration.showNotification(d.title||'GrantHunter',{body:d.body||'New matches!',data:{url:d.url||'/'}}));});self.addEventListener('notificationclick',function(e){e.notification.close();e.waitUntil(clients.openWindow(e.notification.data.url));});"""
    return Response(content=js,media_type="application/javascript")
