from __future__ import annotations
import json, os, shutil, subprocess, sys, threading, uuid, webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import agent
import setup_manager
import managed_comfyui

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", ROOT))
DATA = Path(os.environ.get("VIDEODIRECTOR_HOME", Path.home() / "VideoDirectorAI"))
PROJECTS = DATA / "projects"
TOOLS = {
    "opencut": ("OpenCut", ROOT / "tools/opencut", "Video editor (upstream source)"),
    "opencut-classic": ("OpenCut Classic", ROOT / "tools/opencut-classic", "Classic editor source"),
    "opendub": ("OpenDub", ROOT / "tools/opendub", "Dialogue dubbing and audio workflow"),
    "voicestudio": ("VoiceStudio", ROOT / "tools/voicestudio", "Voice and speech workspace"),
    "ltx-desktop": ("LTX Desktop", ROOT / "tools/ltx-desktop", "AI video generation workspace"),
}
LOCK = threading.Lock()

def now():
    return datetime.now(timezone.utc).isoformat()

def read_json(path, default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): return default

def tool_status():
    return agent._tool_status()

def projects_list():
    PROJECTS.mkdir(parents=True, exist_ok=True)
    items=[]
    for p in sorted(PROJECTS.iterdir(), key=lambda x:x.stat().st_mtime, reverse=True):
        f=p/"project.json"
        if p.is_dir() and f.exists():
            d=read_json(f,{})
            items.append({"id":p.name,"name":d.get("name",p.name),"updated_at":d.get("updated_at"),"media_count":len(d.get("media",[]))})
    return items

def safe_project(pid):
    if not pid or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in pid):
        raise ValueError("Invalid project id")
    p=(PROJECTS/pid).resolve()
    if p.parent != PROJECTS.resolve(): raise ValueError("Invalid project path")
    return p

def create_project(name):
    clean=" ".join((name or "").split())[:80]
    if not clean: raise ValueError("Project name is required")
    pid=uuid.uuid4().hex[:12]
    p=safe_project(pid)
    for folder in ("media/originals","media/audio","media/generated","exports","scripts","subtitles","references","workflows","logs"):
        (p/folder).mkdir(parents=True,exist_ok=True)
    data={"schema_version":1,"id":pid,"name":clean,"created_at":now(),"updated_at":now(),
          "media":[],"notes":"","workflow":{"analysis":"not-started","script":"not-started","voice":"not-started","generation":"not-started","edit":"not-started","export":"not-started"}}
    (p/"project.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    return data

def inspect_media(path):
    ffprobe=shutil.which("ffprobe")
    if not ffprobe: return {"metadata_status":"ffprobe-not-installed"}
    try:
        raw=subprocess.run([ffprobe,"-v","error","-show_entries","format=duration,format_name:stream=codec_type,codec_name,width,height,r_frame_rate","-of","json",str(path)],capture_output=True,text=True,timeout=20,check=True)
        return {"metadata_status":"ok","metadata":json.loads(raw.stdout)}
    except Exception as e: return {"metadata_status":"probe-failed","detail":str(e)[:300]}

def launch_tool(key):
    if key not in TOOLS:
        return agent.FUNCTIONS["open_tool"]({"tool_id":key})
    name,path,role=TOOLS[key]
    configured=os.environ.get("VD_LAUNCH_"+key.upper().replace("-","_"))
    if configured:
        subprocess.Popen(configured, shell=True, cwd=str(path if path.exists() else ROOT))
        return {"ok":True,"mode":"configured-command","message":name+" launch command started"}
    if not path.exists(): return {"ok":False,"mode":"missing","message":"Run scripts\\setup-tools.bat first to download the source."}
    if os.name=="nt": os.startfile(str(path))
    elif sys.platform=="darwin": subprocess.Popen(["open",str(path)])
    else: subprocess.Popen(["xdg-open",str(path)])
    return {"ok":True,"mode":"source-folder","message":"Opened the original source folder. Build/install the upstream app using its own README."}

class Handler(BaseHTTPRequestHandler):
    server_version="VideoDirectorLocal/0.2"
    def log_message(self,*args): pass
    def send_json(self,obj,status=200):
        body=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store"); self.send_header("X-Content-Type-Options","nosniff"); self.end_headers(); self.wfile.write(body)
    def read_body(self,limit=2*1024*1024):
        length=int(self.headers.get("Content-Length","0"))
        if length<0 or length>limit: raise ValueError("Request body too large")
        return self.rfile.read(length)
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=="/api/status":
            self.send_json({"ok":True,"app":"VideoDirector AI","version":"0.3.0","tools":tool_status(),"projects":projects_list(),"ffmpeg":bool(shutil.which("ffmpeg")),"ffprobe":bool(shutil.which("ffprobe")),"comfyui":managed_comfyui.snapshot()}); return
        if u.path=="/api/projects":
            self.send_json({"projects":projects_list()}); return
        if u.path=="/api/chats":
            self.send_json({"chats":agent.list_chats()}); return
        if u.path.startswith("/api/chats/"):
            try: self.send_json({"chat":agent.get_chat(u.path.rsplit("/",1)[-1])})
            except ValueError as e: self.send_json({"error":str(e)},404)
            return
        if u.path=="/api/settings":
            self.send_json({"settings":agent.get_settings(),"ollama":agent.ollama_models()}); return
        if u.path=="/api/models":
            self.send_json(agent.ollama_models()); return
        if u.path=="/api/setup/status":
            status=setup_manager.snapshot()
            status["comfyui_runtime"]=managed_comfyui.snapshot()
            self.send_json(status); return
        if u.path.startswith("/api/projects/"):
            pid=u.path.split("/")[-1]
            try:
                d=read_json(safe_project(pid)/"project.json",None)
                if d is None: raise FileNotFoundError()
                self.send_json(d)
            except FileNotFoundError: self.send_json({"error":"Project not found"},404)
            except ValueError as e: self.send_json({"error":str(e)},400)
            return
        if u.path=="/":
            html=(RESOURCE_ROOT/"app"/"index.html").read_bytes()
            self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(html))); self.end_headers(); self.wfile.write(html); return
        self.send_json({"error":"Not found"},404)
    def do_POST(self):
        u=urlparse(self.path)
        origin=self.headers.get("Origin")
        if origin:
            parsed_origin=urlparse(origin)
            if parsed_origin.hostname not in {"127.0.0.1","localhost","::1"} or parsed_origin.port not in {None,self.server.server_port}:
                self.send_json({"error":"Cross-origin requests are not allowed."},403); return
        try:
            if u.path.startswith("/api/projects/") and u.path.endswith("/media"):
                pid=u.path.split("/")[-2]; p=safe_project(pid); f=p/"project.json"; d=read_json(f,None)
                if d is None: self.send_json({"error":"Project not found"},404); return
                name=parse_qs(u.query).get("name",["video.mp4"])[0]
                name=Path(name.replace("\\","/")).name
                ext=Path(name).suffix.lower()
                if ext not in {".mp4",".mov",".mkv",".webm",".avi",".m4v",".mp3",".wav",".m4a",".aac",".flac",".srt",".png",".jpg",".jpeg",".webp",".json"}:
                    self.send_json({"error":"Unsupported media type"},415); return
                length=int(self.headers.get("Content-Length","0"))
                if length<=0: self.send_json({"error":"Empty upload"},400); return
                if length>20*1024*1024*1024: self.send_json({"error":"File exceeds the 20 GB upload limit"},413); return
                dest=p/"workflows" if ext==".json" else p/"references" if ext in {".png",".jpg",".jpeg",".webp"} else p/"media"/("audio" if ext in {".mp3",".wav",".m4a",".aac",".flac"} else "originals")
                dest.mkdir(parents=True,exist_ok=True)
                target=dest/(uuid.uuid4().hex[:8]+"_"+name); remaining=length
                with target.open("wb") as out:
                    while remaining:
                        chunk=self.rfile.read(min(1024*1024,remaining))
                        if not chunk: raise IOError("Upload ended before all bytes arrived")
                        out.write(chunk); remaining-=len(chunk)
                if ext==".json":
                    try:
                        obj=json.loads(target.read_text(encoding="utf-8"))
                        prompt=obj.get("prompt",obj)
                        if not isinstance(prompt,dict) or not prompt or not all(isinstance(v,dict) and "class_type" in v for v in prompt.values()):
                            raise ValueError("Upload a ComfyUI API-format workflow JSON, not the regular canvas export.")
                    except Exception as e:
                        target.unlink(missing_ok=True)
                        raise ValueError(str(e))
                    metadata={"metadata_status":"comfyui-api-workflow"}
                else:
                    metadata=inspect_media(target)
                item={"id":uuid.uuid4().hex[:10],"name":name,"relative_path":str(target.relative_to(p)).replace("\\\\","/"),"size_bytes":length,"added_at":now(),**metadata}
                d.setdefault("media",[]).append(item); d["updated_at"]=now()
                f.write_text(json.dumps(d,indent=2),encoding="utf-8")
                self.send_json({"ok":True,"media":item}); return
            if u.path=="/api/projects":
                d=json.loads(self.read_body() or b"{}"); self.send_json(create_project(d.get("name",""))); return
            if u.path.startswith("/api/projects/") and u.path.endswith("/notes"):
                pid=u.path.split("/")[-2]; p=safe_project(pid); f=p/"project.json"; d=read_json(f,None)
                if d is None: self.send_json({"error":"Project not found"},404); return
                d["notes"]=json.loads(self.read_body() or b"{}").get("notes","")[:20000]; d["updated_at"]=now()
                f.write_text(json.dumps(d,indent=2),encoding="utf-8"); self.send_json({"ok":True}); return
            if u.path=="/api/chats":
                self.send_json({"chat":agent.new_chat()}); return
            if u.path=="/api/chat":
                body=json.loads(self.read_body(256*1024) or b"{}")
                result=agent.chat(body.get("chat_id"),body.get("message",""),body.get("project_id"))
                self.send_json(result); return
            if u.path=="/api/settings":
                body=json.loads(self.read_body() or b"{}")
                self.send_json({"settings":agent.save_settings(body)}); return
            if u.path=="/api/setup/start":
                body=json.loads(self.read_body() or b"{}")
                self.send_json(setup_manager.start(body.get("target","all"))); return
            if u.path.startswith("/api/tools/") and u.path.endswith("/launch"):
                key=u.path.split("/")[-2]; self.send_json(launch_tool(key)); return
            self.send_json({"error":"Not found"},404)
        except (ValueError,json.JSONDecodeError) as e: self.send_json({"error":str(e)},400)
        except RuntimeError as e: self.send_json({"error":str(e)},503)
        except Exception as e: self.send_json({"error":str(e)[:500]},500)

def main():
    PROJECTS.mkdir(parents=True,exist_ok=True)
    (DATA/"chats").mkdir(parents=True,exist_ok=True)
    host=os.environ.get("VIDEODIRECTOR_HOST","127.0.0.1")
    port=int(os.environ.get("VIDEODIRECTOR_PORT","8765"))
    server=ThreadingHTTPServer((host,port),Handler)
    threading.Thread(target=server.serve_forever,daemon=True,name="VideoDirector-API").start()
    print(f"VideoDirector AI running at http://{host}:{port}")
    print(f"Project data: {DATA}")
    # ComfyUI is a private child process managed by this app, never a second UI.
    managed_comfyui.ensure_started()
    try:
        import webview
        webview.create_window("VideoDirector AI", f"http://{host}:{port}", width=1440, height=920, min_size=(980,680))
        webview.start()
    except ImportError:
        if getattr(sys, "frozen", False):
            raise RuntimeError("The desktop window component is missing from this build. Download the latest Windows EXE.")
        webbrowser.open(f"http://{host}:{port}")
        server.serve_forever()

if __name__=="__main__": main()
