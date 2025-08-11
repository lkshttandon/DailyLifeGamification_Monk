# app.py
import os
import uuid
import pandas as pd
from datetime import datetime, date, timedelta
from dateutil.parser import isoparse
import streamlit as st

APP_TITLE = "Monk-Mode Pillars"
DATA_DIR = "data"
TASKS_CSV = os.path.join(DATA_DIR, "tasks.csv")
PROGRESS_CSV = os.path.join(DATA_DIR, "progress.csv")
BADGES_CSV = os.path.join(DATA_DIR, "badges.csv")
USERS_CSV = os.path.join(DATA_DIR, "users.csv")

# ====== Pillars ======
PILLARS = [
    "Body",
    "Mind: Coding",
    "Mind: Learning",
    "Connection",
    "Service",
    "Reflection",
    "Leisure (Gaming)",
]

# ---------- Data layer ----------
def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)

def _row(name, cat, pts=10, active=1):
    return {
        "task_id": str(uuid.uuid4()),
        "name": name,
        "category": cat,            # one of PILLARS
        "default_points": int(pts),
        "active": int(active),
    }

def default_tasks():
    """
    Preset built around pillars with 5–6 hrs Coding, Job Search blocks, and Gaming.
    You can toggle tasks in Settings.
    """
    rows = []

    # ===== Body =====
    rows += [
        _row("Make bed & water", "Body", 5),
        _row("Light exercise (AM 15–20m)", "Body", 10),
        _row("Walk/Sunlight (10–20m)", "Body", 10),
        _row("PM Workout (20–40m)", "Body", 20),
    ]

    # ===== Mind: Coding (Deep Work 5 mandatory + 1 optional) =====
    # Each block = ~60m
    for i in range(1, 6):  # 5h core
        rows.append(_row(f"Deep Work — Coding Block {i}", "Mind: Coding", 20))
    rows.append(_row("Deep Work — Coding Block 6 (optional)", "Mind: Coding", 15, active=0))

    # ===== Mind: Learning (Reading, tutorials, small practice) =====
    rows += [
        _row("Study/Reading (30–60m)", "Mind: Learning", 10),
        _row("Side Project / Notes (30–60m)", "Mind: Learning", 10),
    ]

    # ===== Connection =====
    rows += [
        _row("Ping 1 person (msg/call)", "Connection", 10),
    ]

    # ===== Service =====
    rows += [
        _row("Micro-service (help someone / share resource)", "Service", 10),
        _row("Household task / cooking", "Service", 5),
    ]

    # ===== Reflection =====
    rows += [
        _row("Breath/Meditation (10–15m)", "Reflection", 10),
        _row("Journal (3 lines)", "Reflection", 10),
    ]

    # ===== Leisure (Gaming) =====
    rows += [
        _row("Gaming (45–60m, intentional, no doomscroll)", "Leisure (Gaming)", 8),
        _row("New media (no repeat shows)", "Leisure (Gaming)", 5),
    ]

    # ===== Job Search (priority while hunting) =====
    rows += [
        _row("Job Search Block 1 (90–120m)", "Mind: Coding", 20),
        _row("Job Search Block 2 (90–120m)", "Mind: Coding", 20),
    ]

    return pd.DataFrame(rows)

def bootstrap_files():
    ensure_data_dir()
    if not os.path.exists(TASKS_CSV):
        default_tasks().to_csv(TASKS_CSV, index=False)
    if not os.path.exists(PROGRESS_CSV):
        pd.DataFrame(columns=["date_iso", "task_id", "completed", "points_awarded", "ts"]).to_csv(
            PROGRESS_CSV, index=False
        )
    if not os.path.exists(BADGES_CSV):
        pd.DataFrame(columns=["badge_id", "name", "description", "date_earned"]).to_csv(BADGES_CSV, index=False)
    if not os.path.exists(USERS_CSV):
        pd.DataFrame([{"user_id": "me", "display_name": "You"}]).to_csv(USERS_CSV, index=False)

@st.cache_data
def load_tasks():
    df = pd.read_csv(TASKS_CSV)
    # Backfill if user has older CSV without pillars
    if "category" not in df.columns:
        df["category"] = "Mind: Coding"
    return df

@st.cache_data
def load_progress():
    df = pd.read_csv(PROGRESS_CSV)
    if not df.empty:
        df["completed"] = df["completed"].astype(int)
        df["points_awarded"] = df["points_awarded"].fillna(0).astype(int)
    return df

@st.cache_data
def load_badges():
    return pd.read_csv(BADGES_CSV)

def write_tasks(df):
    df.to_csv(TASKS_CSV, index=False)
    load_tasks.clear()

def write_progress(df):
    df.to_csv(PROGRESS_CSV, index=False)
    load_progress.clear()

def write_badges(df):
    df.to_csv(BADGES_CSV, index=False)
    load_badges.clear()

# ---------- Gamification ----------
def level_from_points(points: int) -> int:
    return points // 100 + 1

def compute_daily_totals(progress_df, tasks_df):
    if progress_df.empty:
        return pd.DataFrame(columns=["date_iso", "points", "completed_count"])
    merged = progress_df.merge(tasks_df[["task_id", "name", "category"]], on="task_id", how="left")
    daily = merged.groupby("date_iso").agg(points=("points_awarded", "sum"), completed_count=("completed", "sum")).reset_index()
    return daily.sort_values("date_iso")

def compute_total_points(progress_df):
    if progress_df.empty:
        return 0
    return int(progress_df["points_awarded"].sum())

def tasks_completed_on_date(progress_df, day_iso):
    if progress_df.empty:
        return 0
    df = progress_df[progress_df["date_iso"] == day_iso]
    return int(df["completed"].sum()) if not df.empty else 0

def active_task_count(tasks_df):
    return int(tasks_df[tasks_df["active"] == 1].shape[0])

def compute_streak(progress_df, tasks_df, min_tasks_for_streak=5):
    if progress_df.empty:
        return 0
    streak = 0
    today = date.today()
    for i in range(0, 365):
        day = today - timedelta(days=i)
        day_iso = day.isoformat()
        if tasks_completed_on_date(progress_df, day_iso) >= min_tasks_for_streak:
            streak += 1
        else:
            break
    return streak

def earnable_badges(total_points, streak, tasks_df, progress_df):
    earned = []
    if total_points >= 100:
        earned.append(("point-100", "100 Points", "First 100 lifetime points"))
    if total_points >= 1000:
        earned.append(("point-1000", "1,000 Points", "Four digits!"))
    if streak >= 3:
        earned.append(("streak-3", "3-Day Streak", "Consistency building up"))
    if streak >= 7:
        earned.append(("streak-7", "7-Day Streak", "A week of momentum"))
    # Perfect day
    today_iso = date.today().isoformat()
    if active_task_count(tasks_df) > 0 and tasks_completed_on_date(progress_df, today_iso) == active_task_count(tasks_df):
        earned.append(("perfect-day", "Perfect Day", "Completed all active tasks today"))
    return earned

def sync_badges(badges_df, to_earn):
    have_ids = set(badges_df["badge_id"].tolist()) if not badges_df.empty else set()
    new_rows = []
    for badge_id, name, desc in to_earn:
        if badge_id not in have_ids:
            new_rows.append(
                {"badge_id": badge_id, "name": name, "description": desc, "date_earned": date.today().isoformat()}
            )
    if new_rows:
        badges_df = pd.concat([badges_df, pd.DataFrame(new_rows)], ignore_index=True)
        write_badges(badges_df)
    return badges_df

# ---------- Helpers for pillar metrics ----------
CODING_BLOCK_KEYWORD = "Deep Work — Coding Block"
JOB_SEARCH_KEYWORD = "Job Search Block"
GAMING_KEYWORD = "Gaming"

def coding_blocks_today(progress_df, tasks_df):
    today_iso = date.today().isoformat()
    if progress_df.empty:
        return 0, 0
    merged = progress_df.merge(tasks_df[["task_id", "name", "category"]], on="task_id", how="left")
    today = merged[merged["date_iso"] == today_iso]
    if today.empty:
        return 0, 0
    done = today[(today["completed"] == 1) & (today["name"].str.contains(CODING_BLOCK_KEYWORD))]
    total = tasks_df[(tasks_df["active"] == 1) & (tasks_df["name"].str.contains(CODING_BLOCK_KEYWORD))]
    return int(done.shape[0]), int(total.shape[0])

def job_search_blocks_today(progress_df, tasks_df):
    today_iso = date.today().isoformat()
    if progress_df.empty:
        return 0, 0
    merged = progress_df.merge(tasks_df[["task_id", "name", "category"]], on="task_id", how="left")
    today = merged[merged["date_iso"] == today_iso]
    if today.empty:
        return 0, 0
    done = today[(today["completed"] == 1) & (today["name"].str.contains(JOB_SEARCH_KEYWORD))]
    total = tasks_df[(tasks_df["active"] == 1) & (tasks_df["name"].str.contains(JOB_SEARCH_KEYWORD))]
    return int(done.shape[0]), int(total.shape[0])

def gaming_done_today(progress_df, tasks_df):
    today_iso = date.today().isoformat()
    if progress_df.empty:
        return 0
    merged = progress_df.merge(tasks_df[["task_id", "name", "category"]], on="task_id", how="left")
    today = merged[merged["date_iso"] == today_iso]
    if today.empty:
        return 0
    return int(today[(today["completed"] == 1) & (today["name"].str.contains(GAMING_KEYWORD))].shape[0])

def pillar_list(tasks_df):
    return sorted(tasks_df["category"].dropna().unique().tolist())

def filter_tasks_by_pillar(tasks_df, pillar):
    if pillar == "All":
        return tasks_df[tasks_df["active"] == 1]
    return tasks_df[(tasks_df["active"] == 1) & (tasks_df["category"] == pillar)]

# ---------- UI ----------
def sidebar_summary(tasks_df, progress_df, badges_df):
    st.sidebar.title("📊 Today & Lifetime")
    today_iso = date.today().isoformat()
    today_done = tasks_completed_on_date(progress_df, today_iso)
    total_pts = compute_total_points(progress_df)
    lvl = level_from_points(total_pts)
    streak = compute_streak(progress_df, tasks_df)

    # Coding & Job search progress bars
    c_done, c_total = coding_blocks_today(progress_df, tasks_df)
    j_done, j_total = job_search_blocks_today(progress_df, tasks_df)

    st.sidebar.metric("✅ Tasks done today", f"{today_done}/{active_task_count(tasks_df)}")
    st.sidebar.metric("⭐ Points", f"{total_pts}")
    st.sidebar.metric("🏅 Level", f"{lvl}")
    st.sidebar.metric("🔥 Streak", f"{streak} days")

    st.sidebar.markdown("---")
    st.sidebar.subheader("⏱ Priority Blocks")
    st.sidebar.progress(c_done / max(1, c_total))
    st.sidebar.caption(f"Mind: Coding — {c_done}/{c_total} deep-work blocks")

    if j_total > 0:
        st.sidebar.progress(j_done / j_total)
        st.sidebar.caption(f"Job Search — {j_done}/{j_total} blocks")

    # Badges
    if not badges_df.empty:
        st.sidebar.markdown("---")
        st.sidebar.subheader("🎖 Badges")
        for _, r in badges_df.iterrows():
            st.sidebar.write(f"**{r['name']}** — *{r['description']}* ({r['date_earned']})")

def dashboard(tasks_df, progress_df):
    st.header("🏠 Dashboard")
    st.caption("Filter by pillar to keep focus tight. Check off blocks as you complete them.")

    # Pillar filter
    pillar_options = ["All"] + PILLARS
    valid_pillars = [p for p in pillar_options if p == "All" or p in pillar_list(tasks_df)]
    pillar = st.selectbox("Pillar", valid_pillars, index=valid_pillars.index("Mind: Coding") if "Mind: Coding" in valid_pillars else 0)

    # KPIs for coding / job search / gaming
    st.markdown("### ⏱ Today’s Priority")
    col_a, col_b, col_c = st.columns(3)
    c_done, c_total = coding_blocks_today(progress_df, tasks_df)
    j_done, j_total = job_search_blocks_today(progress_df, tasks_df)
    g_done = gaming_done_today(progress_df, tasks_df)

    with col_a:
        st.metric("Mind: Coding blocks", f"{c_done}/{c_total}")
        st.progress(c_done / max(1, c_total))
    with col_b:
        st.metric("Job Search blocks", f"{j_done}/{j_total}")
        st.progress(j_done / max(1, j_total))
    with col_c:
        st.metric("Gaming done?", "Yes" if g_done > 0 else "Not yet")

    st.markdown("---")
    st.subheader("✅ Tasks")
    today_iso = date.today().isoformat()
    active = filter_tasks_by_pillar(tasks_df, pillar)
    if active.empty:
        st.info("No active tasks for this pillar. Enable or add tasks in **Settings → Tasks**.")
        return

    todays = progress_df[progress_df["date_iso"] == today_iso] if not progress_df.empty else pd.DataFrame()
    completed_ids = set(todays[todays["completed"] == 1]["task_id"].tolist()) if not todays.empty else set()

    # Group by pillar sections
    groups = active.groupby("category")
    updates = []
    for cat, gdf in groups:
        st.markdown(f"#### {cat}")
        cols = st.columns(2)
        for i, row in gdf.reset_index(drop=True).iterrows():
            c = cols[i % 2]
            checked = row["task_id"] in completed_ids
            new_checked = c.checkbox(
                f"{row['name']}  ·  (+{row['default_points']} pts)",
                value=checked,
                key=f"chk_{row['task_id']}"
            )
            if new_checked != checked:
                updates.append((row["task_id"], new_checked, int(row["default_points"])))

    if updates:
        p = progress_df.copy()
        for task_id, done, pts in updates:
            mask = (p["date_iso"] == today_iso) & (p["task_id"] == task_id)
            if mask.any():
                p.loc[mask, "completed"] = 1 if done else 0
                p.loc[mask, "points_awarded"] = pts if done else 0
                p.loc[mask, "ts"] = datetime.now().isoformat()
            else:
                p = pd.concat(
                    [
                        p,
                        pd.DataFrame(
                            [
                                {
                                    "date_iso": today_iso,
                                    "task_id": task_id,
                                    "completed": 1 if done else 0,
                                    "points_awarded": pts if done else 0,
                                    "ts": datetime.now().isoformat(),
                                }
                            ]
                        ),
                    ],
                    ignore_index=True,
                )
        write_progress(p)
        st.success("Saved today’s progress.")
        st.rerun()

    st.markdown("---")
    st.subheader("📈 Pillar Trends")
    merged = progress_df.merge(tasks_df[["task_id", "name", "category"]], on="task_id", how="left")
    if merged.empty:
        st.caption("Complete a few tasks to see charts.")
    else:
        # Points by day for selected pillar
        if pillar == "All":
            daily = merged.groupby(["date_iso"]).agg(points=("points_awarded", "sum")).reset_index()
        else:
            daily = merged[merged["category"] == pillar].groupby(["date_iso"]).agg(points=("points_awarded", "sum")).reset_index()
        if daily.empty:
            st.caption("No data yet for this pillar.")
        else:
            st.line_chart(daily.set_index("date_iso")[["points"]])

def page_stats(tasks_df, progress_df):
    st.header("📊 Stats")
    total_pts = compute_total_points(progress_df)
    lvl = level_from_points(total_pts)
    streak = compute_streak(progress_df, tasks_df)
    col1, col2, col3 = st.columns(3)
    col1.metric("⭐ Total Points", total_pts)
    col2.metric("🏅 Level", lvl)
    col3.metric("🔥 Current Streak", f"{streak} days")

    st.markdown("### Points by Pillar (lifetime)")
    if progress_df.empty:
        st.info("No data yet.")
    else:
        merged = progress_df.merge(tasks_df[["task_id", "category"]], on="task_id", how="left")
        by_pillar = merged.groupby("category").agg(points=("points_awarded", "sum")).reset_index().sort_values("points", ascending=False)
        st.dataframe(by_pillar, use_container_width=True)

    st.markdown("### Raw logs")
    st.dataframe(progress_df.sort_values("ts", ascending=False), use_container_width=True)

def page_badges(tasks_df, progress_df, badges_df):
    st.header("🎖 Badges")
    total_pts = compute_total_points(progress_df)
    streak = compute_streak(progress_df, tasks_df)
    to_earn = earnable_badges(total_pts, streak, tasks_df, progress_df)
    badges_df = sync_badges(badges_df, to_earn)

    if badges_df.empty:
        st.info("No badges yet. Complete tasks to start earning!")
    else:
        for _, r in badges_df.sort_values("date_earned").iterrows():
            st.success(f"**{r['name']}** — {r['description']}  *(earned {r['date_earned']})*")

    st.markdown("---")
    st.caption("Badges are earned automatically from your activity.")

def page_settings(tasks_df):
    st.header("⚙️ Settings")
    st.subheader("Tasks")
    st.caption("Activate/deactivate tasks, tweak points, or add new ones. Categories = pillars.")

    edit_df = tasks_df.copy()
    edit_df["active"] = edit_df["active"].astype(int)
    st.dataframe(edit_df[["name", "category", "default_points", "active"]], use_container_width=True)

    with st.expander("➕ Add a new task"):
        name = st.text_input("Task name")
        cat = st.selectbox("Pillar (category)", options=PILLARS)
        pts = st.number_input("Default points", min_value=1, max_value=100, value=10, step=1)
        active = st.checkbox("Active", value=True)
        if st.button("Add task"):
            if name.strip():
                new_row = {
                    "task_id": str(uuid.uuid4()),
                    "name": name.strip(),
                    "category": cat.strip(),
                    "default_points": int(pts),
                    "active": 1 if active else 0,
                }
                new_df = pd.concat([tasks_df, pd.DataFrame([new_row])], ignore_index=True)
                write_tasks(new_df)
                st.success("Task added.")
                st.rerun()
            else:
                st.error("Please provide a task name.")

    st.markdown("---")
    st.subheader("Activate / Deactivate & Adjust Points")
    for _, r in tasks_df.iterrows():
        col1, col2, col3, col4 = st.columns([5, 2, 2, 2])
        with col1:
            st.write(f"**{r['name']}** — *{r['category']}*")
        with col2:
            new_pts = st.number_input(
                "Points",
                key=f"pts_{r['task_id']}",
                value=int(r["default_points"]),
                min_value=1,
                max_value=100,
            )
        with col3:
            is_active = st.checkbox("Active", value=bool(r["active"]), key=f"act_{r['task_id']}")
        with col4:
            if st.button("Save", key=f"save_{r['task_id']}"):
                df = tasks_df.copy()
                idx = df["task_id"] == r["task_id"]
                df.loc[idx, "default_points"] = int(new_pts)
                df.loc[idx, "active"] = 1 if is_active else 0
                write_tasks(df)
                st.success("Saved.")
                st.rerun()

def main():
    st.set_page_config(page_title=APP_TITLE, page_icon="🧭", layout="wide")
    st.title("🧭 Monk-Mode — Pillars & Priority")

    bootstrap_files()

    tasks_df = load_tasks()
    progress_df = load_progress()
    badges_df = load_badges()

    # Sidebar overview
    sidebar_summary(tasks_df, progress_df, badges_df)

    tabs = st.tabs(["🏠 Dashboard", "📊 Stats", "🎖 Badges", "⚙️ Settings"])
    with tabs[0]:
        dashboard(tasks_df, progress_df)
    with tabs[1]:
        page_stats(tasks_df, progress_df)
    with tabs[2]:
        page_badges(tasks_df, progress_df, badges_df)
    with tabs[3]:
        page_settings(tasks_df)

    st.markdown("---")
    st.caption("Data is stored locally in `data/` as CSV files. You can back them up or edit them directly.")

if __name__ == "__main__":
    main()
