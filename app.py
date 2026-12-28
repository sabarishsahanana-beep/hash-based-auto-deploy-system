import os
import shutil
import tempfile
import zipfile
from flask import Flask, request, render_template_string
from werkzeug.exceptions import RequestEntityTooLarge
import config
from hasher import compute_folder_hash
from deployer import (
    check_hash_exists,
    deploy_project,
    save_deployment,
    get_deployment_history,
    get_project_summaries,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_SIZE_MB * 1024 * 1024

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Hash-Based Auto-Deploy System</title>
  <style>
    :root {
      --bg-base: #110f0e;
      --bg-sidebar: #161312;
      --bg-card: rgba(28, 24, 22, 0.85);
      --border: #2e2622;
      --accent: #f15a24;
      --accent-hover: #ff6e3a;
      --text-main: #f5f2f0;
      --text-muted: #9e918a;
      --success-bg: rgba(46, 125, 50, 0.18);
      --success-text: #81c784;
      --success-border: rgba(76, 175, 80, 0.4);
      --skip-bg: rgba(245, 158, 11, 0.12);
      --skip-text: #fbbf24;
      --skip-border: rgba(245, 158, 11, 0.45);
      --err-bg: rgba(239, 68, 68, 0.14);
      --err-text: #f87171;
      --err-border: rgba(239, 68, 68, 0.45);
    }

    html { scroll-behavior: smooth; }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
      background:
        radial-gradient(circle at 80% 0%, rgba(241, 90, 36, 0.22), transparent 45%),
        radial-gradient(circle at 20% 20%, rgba(180, 60, 20, 0.12), transparent 40%),
        var(--bg-base);
      color: var(--text-main);
      min-height: 100vh;
      display: flex;
    }

    /* Sticky Sidebar */
    .sidebar {
      width: 240px;
      height: 100vh;
      position: sticky;
      top: 0;
      background: var(--bg-sidebar);
      border-right: 1px solid var(--border);
      padding: 24px 16px;
      display: flex;
      flex-direction: column;
      flex-shrink: 0;
    }
    .brand {
      font-size: 16px;
      font-weight: 700;
      letter-spacing: 1px;
      color: #fff;
      margin-bottom: 20px;
      padding: 0 8px;
    }
    .brand span { color: var(--accent); }
    .btn-new {
      background: var(--accent);
      color: #fff;
      border: none;
      border-radius: 6px;
      padding: 10px 14px;
      font-weight: 600;
      font-size: 14px;
      cursor: pointer;
      width: 100%;
      margin-bottom: 24px;
      transition: background 0.2s, transform 0.15s;
      text-align: center;
      text-decoration: none;
    }
    .btn-new:hover { background: var(--accent-hover); transform: translateY(-1px); }
    .nav-item {
      padding: 10px 12px;
      border-radius: 6px;
      color: var(--text-muted);
      font-size: 14px;
      margin-bottom: 6px;
      text-decoration: none;
      display: block;
      transition: background 0.2s, color 0.2s;
    }
    .nav-item.active {
      background: rgba(241, 90, 36, 0.14);
      color: var(--accent);
      border-left: 3px solid var(--accent);
      font-weight: 600;
    }
    .nav-item:hover:not(.active) {
      background: rgba(255, 255, 255, 0.05);
      color: var(--text-main);
    }

    /* Main Content */
    .main {
      flex: 1;
      padding: 28px 36px;
      max-width: 1220px;
      width: 100%;
    }
    section { scroll-margin-top: 24px; }
    .breadcrumb {
      font-size: 12px;
      color: var(--text-muted);
      margin-bottom: 8px;
    }
    .header-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 20px;
    }
    .header-title {
      display: flex;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
    }
    .header-title h1 {
      font-size: 26px;
      font-weight: 700;
    }
    .pill {
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 999px;
      background: #1f1a18;
      border: 1px solid var(--border);
      color: var(--text-muted);
    }
    .pill.live {
      color: #81c784;
      border-color: rgba(76, 175, 80, 0.35);
      background: rgba(46, 125, 50, 0.15);
    }
    .pill.live::before {
      content: "● ";
      color: var(--accent);
    }

    /* Stats Row */
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 16px;
      margin-bottom: 20px;
    }
    .stat-card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 18px;
    }
    .stat-label { font-size: 12px; color: var(--text-muted); margin-bottom: 4px; }
    .stat-value { font-size: 22px; font-weight: 700; color: #fff; }
    .stat-value span { font-size: 13px; color: var(--accent); font-weight: 500; margin-left: 6px; }

    /* Cards */
    .card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 22px 24px;
      margin-bottom: 22px;
      backdrop-filter: blur(8px);
    }
    .card h2 { font-size: 18px; margin-bottom: 4px; }
    .card-sub { font-size: 13px; color: var(--text-muted); margin-bottom: 16px; }

    /* Upload Form */
    .form-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
      align-items: end;
      margin-bottom: 16px;
    }
    label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      margin-bottom: 6px;
      color: #e6dfd9;
    }
    input[type="text"] {
      width: 100%;
      background: #141110;
      border: 1px solid #3a2f2a;
      color: var(--text-main);
      padding: 10px 12px;
      border-radius: 6px;
      font-size: 14px;
      outline: none;
    }
    input[type="text"]:focus { border-color: var(--accent); }
    .file-drop {
      border: 1px dashed #6b4335;
      background: rgba(241, 90, 36, 0.05);
      border-radius: 8px;
      padding: 8px 12px;
      display: flex;
      align-items: center;
    }
    input[type="file"] { color: var(--text-muted); font-size: 13px; width: 100%; }
    input[type="file"]::file-selector-button {
      background: #2b2320;
      color: #fff;
      border: 1px solid #443832;
      padding: 6px 12px;
      border-radius: 5px;
      margin-right: 10px;
      cursor: pointer;
    }
    .btn-submit {
      background: var(--accent);
      color: #fff;
      border: none;
      padding: 10px 22px;
      border-radius: 6px;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.2s, transform 0.15s;
    }
    .btn-submit:hover { background: var(--accent-hover); transform: translateY(-1px); }

    /* Status Banner */
    .banner {
      margin-top: 16px;
      padding: 12px 16px;
      border-radius: 8px;
      font-size: 13.5px;
      font-weight: 500;
      border: 1px solid transparent;
    }
    .banner.success { background: var(--success-bg); border-color: var(--success-border); color: var(--success-text); }
    .banner.skip { background: var(--skip-bg); border-color: var(--skip-border); color: var(--skip-text); }
    .banner.error { background: var(--err-bg); border-color: var(--err-border); color: var(--err-text); }

    /* Tables */
    .table-wrap { overflow-x: auto; }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }
    th {
      text-align: left;
      color: var(--text-muted);
      font-weight: 600;
      padding: 10px 12px;
      border-bottom: 1px solid var(--border);
      white-space: nowrap;
    }
    td {
      padding: 12px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.05);
      color: #eae4e0;
      white-space: nowrap;
    }
    tr:hover td { background: rgba(255, 255, 255, 0.02); }
    .mono { font-family: Consolas, Monaco, monospace; color: #d6ccc6; }
    .badge {
      display: inline-block;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
    }
    .badge.ok {
      background: var(--success-bg);
      color: var(--success-text);
      border: 1px solid var(--success-border);
    }

    /* Subtle dark scrollbar */
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: var(--bg-base); }
    ::-webkit-scrollbar-thumb { background: #3a2f2a; border-radius: 4px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--accent); }

    @media (max-width: 900px) {
      .stats-grid, .form-grid { grid-template-columns: 1fr; }
      .sidebar { display: none; }
      .main { padding: 20px; }
    }
  </style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand">AUTO <span>•</span> DEPLOY</div>
    <a href="#upload-section" class="btn-new">+ New Deploy</a>
    <a href="#upload-section" class="nav-item active" data-target="upload-section">Overview</a>
    <a href="#projects-section" class="nav-item" data-target="projects-section">Projects</a>
    <a href="#history-section" class="nav-item" data-target="history-section">Deployments</a>
  </aside>

  <main class="main">
    <div class="breadcrumb">Projects / Auto-Deploy Dashboard</div>
    <div class="header-row">
      <div class="header-title">
        <h1>Hash-Based Auto-Deploy System</h1>
        <span class="pill live">LocalStack Connected</span>
      </div>
      <div>
        <span class="pill">{{ region }} • 127.0.0.1:5000</span>
        <span class="pill">Staging v1.0</span>
      </div>
    </div>

    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">Active Projects</div>
        <div class="stat-value">{{ project_summaries|length }}<span>Tracked</span></div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Total Deployments</div>
        <div class="stat-value">{{ history|length }}<span>Verified</span></div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Upload Limit</div>
        <div class="stat-value">{{ max_mb }} MB<span>.zip only</span></div>
      </div>
    </div>

    <section class="card" id="upload-section">
      <h2>Upload &amp; Auto-Deploy</h2>
      <p class="card-sub">Upload a project zip archive to verify its SHA-256 fingerprint and deploy only on changes.</p>

      <form method="post" enctype="multipart/form-data">
        <div class="form-grid">
          <div>
            <label for="project_name">Project Name</label>
            <input type="text" id="project_name" name="project_name" list="existing_projects" placeholder="e.g. demo-app" required>
            <datalist id="existing_projects">
              {% for p in project_summaries %}
                <option value="{{ p.project_name }}">
              {% endfor %}
            </datalist>
          </div>
          <div>
            <label for="zip_file">Project ZIP (max {{ max_mb }} MB)</label>
            <div class="file-drop">
              <input type="file" id="zip_file" name="zip_file" accept=".zip" required>
            </div>
          </div>
        </div>
        <button type="submit" class="btn-submit">Upload &amp; Deploy</button>
      </form>

      {% if message %}
        <div class="banner {{ msg_type }}">{{ message }}</div>
      {% endif %}
    </section>

    <section class="card" id="projects-section">
      <h2>Projects Overview</h2>
      <p class="card-sub">Latest deployed fingerprint per project</p>
      <div class="table-wrap">
        <table>
          <tr>
            <th>Project</th>
            <th>Latest Hash (SHA-256)</th>
            <th>Status</th>
            <th>Last Deployed (UTC)</th>
          </tr>
          {% for p in project_summaries %}
          <tr>
            <td><b>{{ p.project_name }}</b></td>
            <td class="mono">{{ p.folder_hash[:12] }}...</td>
            <td><span class="badge ok">{{ p.status }}</span></td>
            <td>{{ p.timestamp[:19].replace('T', ' ') }}</td>
          </tr>
          {% else %}
          <tr><td colspan="4" style="color:var(--text-muted);">No projects deployed yet.</td></tr>
          {% endfor %}
        </table>
      </div>
    </section>

    <section class="card" id="history-section">
      <h2>Deployment History (DynamoDB)</h2>
      <p class="card-sub">Complete record of verified deployments</p>
      <div class="table-wrap">
        <table>
          <tr>
            <th>Project</th>
            <th>Hash (SHA-256)</th>
            <th>Static → S3</th>
            <th>Server → EC2</th>
            <th>Status</th>
            <th>Timestamp (UTC)</th>
          </tr>
          {% for item in history %}
          <tr>
            <td>{{ item.project_name }}</td>
            <td class="mono">{{ item.folder_hash[:12] }}...</td>
            <td>{{ item.static_file_count }}</td>
            <td>{{ item.server_file_count }}</td>
            <td><span class="badge ok">{{ item.status }}</span></td>
            <td>{{ item.timestamp[:19].replace('T', ' ') }}</td>
          </tr>
          {% else %}
          <tr><td colspan="6" style="color:var(--text-muted);">No deployments yet.</td></tr>
          {% endfor %}
        </table>
      </div>
    </section>
  </main>

  <script>
    const navLinks = document.querySelectorAll('.nav-item');
    navLinks.forEach(link => {
      link.addEventListener('click', () => {
        navLinks.forEach(l => l.classList.remove('active'));
        link.classList.add('active');
      });
    });
  </script>
</body>
</html>
"""


def safe_extract(zip_ref, target_dir):
    target_abs = os.path.abspath(target_dir)
    for member in zip_ref.namelist():
        dest = os.path.abspath(os.path.join(target_dir, member))
        if not dest.startswith(target_abs):
            raise ValueError("Unsafe zip archive detected (path traversal blocked).")
    zip_ref.extractall(target_dir)


def render_page(message=None, msg_type="success"):
    history = get_deployment_history()
    project_summaries = get_project_summaries(history)
    return render_template_string(
        HTML,
        message=message,
        msg_type=msg_type,
        history=history,
        project_summaries=project_summaries,
        max_mb=config.MAX_UPLOAD_SIZE_MB,
        region=config.REGION,
    )


@app.errorhandler(RequestEntityTooLarge)
def handle_large_file(_error):
    return render_page(
        message=f"Upload rejected: File exceeds the maximum allowed size of {config.MAX_UPLOAD_SIZE_MB} MB.",
        msg_type="error",
    ), 413


@app.route("/", methods=["GET", "POST"])
def index():
    message = None
    msg_type = "success"

    if request.method == "POST":
        project_name = request.form.get("project_name", "").strip()
        uploaded = request.files.get("zip_file")

        if not project_name or not uploaded or not uploaded.filename:
            return render_page("Please provide both a project name and a .zip file.", "error")

        if not uploaded.filename.lower().endswith(".zip"):
            return render_page("Invalid file type: Only .zip archives are accepted.", "error")

        tmp_dir = tempfile.mkdtemp()
        try:
            zip_path = os.path.join(tmp_dir, "upload.zip")
            extract_dir = os.path.join(tmp_dir, "extracted")
            os.makedirs(extract_dir, exist_ok=True)
            uploaded.save(zip_path)

            if not zipfile.is_zipfile(zip_path):
                return render_page("The uploaded file is not a valid or readable .zip archive.", "error")

            with zipfile.ZipFile(zip_path, "r") as zf:
                safe_extract(zf, extract_dir)

            folder_hash = compute_folder_hash(extract_dir)
            existing = check_hash_exists(project_name, folder_hash)

            if existing:
                prior_time = existing.get("timestamp", "")[:19].replace("T", " ")
                message = (
                    f"Skipped: No changes detected — matches previous deployment "
                    f"(Hash: {folder_hash[:12]}... deployed at {prior_time} UTC)."
                )
                msg_type = "skip"
            else:
                s_count, srv_count = deploy_project(project_name, extract_dir)
                save_deployment(project_name, folder_hash, s_count, srv_count)
                message = (
                    f"Deployed successfully! Hash: {folder_hash[:12]}... | "
                    f"Static → S3: {s_count}, Server → EC2: {srv_count}"
                )
                msg_type = "success"
        except (ValueError, RuntimeError) as e:
            message = f"Deployment failed: {e}"
            msg_type = "error"
        except Exception:
            message = "Deployment failed due to an unexpected error. Please verify your zip file and services."
            msg_type = "error"
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return render_page(message, msg_type)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
