from __future__ import annotations
import json, os, sys, time, tempfile, subprocess, shutil, urllib.request, urllib.error, uuid
from urllib.parse import urlparse, urlencode
from pathlib import Path
from datetime import datetime, timezone
import managed_comfyui

DATA = Path(os.environ.get("VIDEODIRECTOR_HOME", Path.home() / "VideoDirectorAI"))
CHATS = DATA / "chats"
SETTINGS = DATA / "settings.json"
OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
MAX_TOOL_ROUNDS = 8

def _now():
    return datetime.now(timezone.utc).isoformat()

def _read(path, default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): return default

def get_settings():
    d = _read(SETTINGS, {})
    return {"model": d.get("model", "qwen3:8b"), "ollama_url": d.get("ollama_url", OLLAMA), "comfyui_url": d.get("comfyui_url", os.environ.get("COMFYUI_HOST", "http://127.0.0.1:8188")),
            "auto_tools": bool(d.get("auto_tools", True)), "theme": d.get("theme", "midnight"),
            "accent": d.get("accent", "violet"), "piper_model_path": d.get("piper_model_path", ""), "piper_python_path": d.get("piper_python_path", ""), "musetalk_dir": d.get("musetalk_dir", ""), "musetalk_python": d.get("musetalk_python", ""), "musetalk_unet": d.get("musetalk_unet", ""), "musetalk_unet_config": d.get("musetalk_unet_config", ""), "musetalk_whisper_dir": d.get("musetalk_whisper_dir", "")}

def save_settings(data):
    old = get_settings()
    allowed = {"model", "ollama_url", "comfyui_url", "auto_tools", "theme", "accent", "piper_model_path", "piper_python_path", "musetalk_dir", "musetalk_python", "musetalk_unet", "musetalk_unet_config", "musetalk_whisper_dir"}
    for k in allowed:
        if k in data: old[k] = data[k]
    old["ollama_url"] = str(old["ollama_url"]).rstrip("/")
    parsed=urlparse(old["ollama_url"])
    if parsed.scheme!="http" or parsed.hostname not in {"127.0.0.1","localhost","::1"} or parsed.username or parsed.password:
        raise ValueError("Ollama must use a local loopback address.")
    parsed_comfy=urlparse(str(old["comfyui_url"]).rstrip("/"))
    if parsed_comfy.scheme!="http" or parsed_comfy.hostname not in {"127.0.0.1","localhost","::1"} or parsed_comfy.username or parsed_comfy.password:
        raise ValueError("ComfyUI must use a local loopback address.")
    old["comfyui_url"]=str(old["comfyui_url"]).rstrip("/")
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(old, indent=2), encoding="utf-8")
    return old

def ollama_models():
    url = get_settings()["ollama_url"] + "/api/tags"
    try:
        req = urllib.request.Request(url, headers={"Accept":"application/json"})
        with urllib.request.urlopen(req, timeout=3) as r: data=json.loads(r.read())
        return {"online": True, "models": [x.get("name") for x in data.get("models", []) if x.get("name")]}
    except Exception as e:
        return {"online": False, "models": [], "error": str(e)[:220]}

def _project(project_id):
    if not project_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in project_id):
        raise ValueError("Invalid project id")
    root=(DATA/"projects"/project_id).resolve()
    if root.parent != (DATA/"projects").resolve(): raise ValueError("Invalid project path")
    data=_read(root/"project.json", None)
    if data is None: raise ValueError("Project not found")
    return root,data

def _piper_runtime_available():
    configured=str(get_settings().get("piper_python_path","")).strip()
    py=configured or (shutil.which("py") if getattr(sys,"frozen",False) else sys.executable)
    if not py: py=shutil.which("python")
    if not py: return False
    cmd=[py,"-c","import piper"]
    try: return subprocess.run(cmd,capture_output=True,timeout=15).returncode==0
    except Exception: return False

def _tool_status():
    base=Path(__file__).resolve().parents[1]
    defs=[
      ("opencut","OpenCut","tools/opencut","editor"),
      ("opencut-classic","OpenCut Classic","tools/opencut-classic","editor"),
      ("opendub","OpenDub","tools/opendub","dubbing"),
      ("voicestudio","VoiceStudio","tools/voicestudio","voice"),
      ("ltx-desktop","LTX Desktop","tools/ltx-desktop","video-generation"),
      ("comfyui","ComfyUI",str(managed_comfyui.COMFY_ROOT),"workflow-engine"),
      ("musetalk","MuseTalk",str(Path(get_settings().get("musetalk_dir") or (DATA/"tools"/"MuseTalk"))),"lip-sync"),
    ]
    out=[]
    for key,name,path,role in defs:
        p=base/path
        out.append({"id":key,"name":name,"role":role,"installed":p.exists() and any(p.iterdir()) if p.exists() else False,
                    "path":str(p),"launch_configured":bool(os.environ.get("VD_LAUNCH_"+key.upper().replace("-","_")))})
    try:
        _comfyui_request("/system_stats",timeout=2)
        comfy_online=True
    except Exception: comfy_online=False
    out += [
      {"id":"piper","name":"Piper TTS","role":"local-text-to-speech","installed":_piper_runtime_available() and bool(get_settings().get("piper_model_path")) and Path(get_settings()["piper_model_path"]).is_file(),"path":get_settings().get("piper_model_path","")},
      {"id":"musetalk-config","name":"MuseTalk inference setup","role":"local-lip-sync","installed":all(bool(get_settings().get(k)) and Path(get_settings()[k]).exists() for k in ("musetalk_dir","musetalk_python","musetalk_unet","musetalk_unet_config","musetalk_whisper_dir")),"path":get_settings().get("musetalk_dir","")},
      {"id":"comfyui-api","name":"ComfyUI API","role":"local-workflow-generation","installed":comfy_online,"path":get_settings()["comfyui_url"],"launch_configured":False},
      {"id":"ollama","name":"Ollama / Qwen","role":"local-agent-model","installed":ollama_models()["online"],"path":get_settings()["ollama_url"],"launch_configured":False},
      {"id":"ffmpeg","name":"FFmpeg","role":"media-processing","installed":bool(shutil.which("ffmpeg")),"path":shutil.which("ffmpeg") or ""},
      {"id":"faster-whisper","name":"faster-whisper","role":"transcription","installed":_has_module("faster_whisper"),"path":"Python package"},
      {"id":"scenedetect","name":"PySceneDetect","role":"scene-detection","installed":bool(shutil.which("scenedetect")),"path":shutil.which("scenedetect") or ""},
    ]
    return out

def _has_module(name):
    try:
        import importlib.util
        return importlib.util.find_spec(name) is not None
    except Exception: return False

def _project_list(_args):
    root=DATA/"projects"; root.mkdir(parents=True,exist_ok=True); rows=[]
    for p in sorted(root.iterdir(), key=lambda x:x.stat().st_mtime, reverse=True):
        d=_read(p/"project.json",None) if p.is_dir() else None
        if d: rows.append({"id":d.get("id",p.name),"name":d.get("name",p.name),"media_count":len(d.get("media",[])),"updated_at":d.get("updated_at")})
    return {"projects":rows}

def _project_details(args):
    p,d=_project(args["project_id"])
    return {"project":{"id":d.get("id"),"name":d.get("name"),"notes":d.get("notes",""),"media":d.get("media",[]),"workflow":d.get("workflow",{}),"characters":_read(p/"characters.json",[]),"shot_list":_read(p/"scripts"/"shotlist.json",{})}}


def _list_characters(args):
    root,data=_project(args["project_id"])
    return {"characters":_read(root/"characters.json", [])}

def _create_character(args):
    root,data=_project(args["project_id"])
    name=str(args.get("name","")).strip()[:80]
    if not name: raise ValueError("Character name is required.")
    if args.get("consent_confirmed") is not True:
        raise ValueError("Confirm this is fictional or that you have permission to use the real person's likeness.")
    path=root/"characters.json"
    chars=_read(path, [])
    existing=next((c for c in chars if c.get("name","").casefold()==name.casefold()),None)
    profile={"id":existing.get("id") if existing else uuid.uuid4().hex[:10],
      "name":name,"visual_description":str(args.get("visual_description",""))[:3000],
      "fixed_identity":str(args.get("fixed_identity",""))[:3000],
      "default_outfit":str(args.get("default_outfit",""))[:1000],
      "voice_notes":str(args.get("voice_notes",""))[:1000],
      "reference_media_ids":args.get("reference_media_ids",[])[:20],
      "updated_at":_now()}
    if existing: chars=[profile if c.get("id")==existing.get("id") else c for c in chars]
    else: chars.append(profile)
    path.write_text(json.dumps(chars,indent=2,ensure_ascii=False),encoding="utf-8")
    return {"character":profile,"message":"Character bible saved. Keep fixed_identity unchanged across shots; vary only approved outfit, action, location and event details."}

def _save_shot_list(args):
    root,data=_project(args["project_id"])
    scenes=args.get("scenes",[])
    if not isinstance(scenes,list) or not scenes or len(scenes)>100: raise ValueError("Provide between 1 and 100 scenes.")
    chars=_read(root/"characters.json", [])
    known={c.get("name","").casefold() for c in chars}
    clean=[]
    for i,s in enumerate(scenes,1):
        if not isinstance(s,dict): raise ValueError("Each scene must be an object.")
        names=s.get("characters",[])
        if not isinstance(names,list): raise ValueError("Scene characters must be a list.")
        unknown=[n for n in names if str(n).casefold() not in known]
        if unknown: raise ValueError("Create character profiles first: "+", ".join(map(str,unknown)))
        clean.append({"scene_number":i,"title":str(s.get("title",""))[:120],
          "event":str(s.get("event",""))[:500],"location":str(s.get("location",""))[:300],
          "characters":names,"outfit_changes":str(s.get("outfit_changes",""))[:500],
          "action":str(s.get("action",""))[:1000],"dialogue":str(s.get("dialogue",""))[:1500],
          "camera_notes":str(s.get("camera_notes",""))[:500],
          "continuity_rule":"Preserve each character's fixed_identity and reference_media_ids. Only change the scene-specific outfit/event/action when listed."})
    result={"project_id":data.get("id"),"project_name":data.get("name"),"scenes":clean,"updated_at":_now()}
    dest=root/"scripts"/"shotlist.json"; dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    return {"saved_to":"scripts/shotlist.json","scene_count":len(clean),"shot_list":result}



def _get_project_media(project_id, media_id):
    root,data=_project(project_id)
    item=next((x for x in data.get("media",[]) if x.get("id")==media_id),None)
    if not item: raise ValueError("Media item not found.")
    source=(root/item["relative_path"]).resolve()
    if root not in source.parents or not source.is_file(): raise ValueError("Media path is invalid.")
    return root,data,item,source

def _register_output(root,data,path,label):
    record={"id":uuid.uuid4().hex[:10],"name":path.name,"relative_path":str(path.relative_to(root)).replace("\\","/"),
      "size_bytes":path.stat().st_size,"added_at":_now(),"metadata_status":label}
    data.setdefault("media",[]).append(record); data["updated_at"]=_now()
    (root/"project.json").write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf-8")
    return record

def _extract_frame(args):
    root,data,item,source=_get_project_media(args["project_id"],args["media_id"])
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed.")
    timestamp=float(args.get("timestamp_seconds",0))
    if timestamp<0 or timestamp>86400: raise ValueError("Timestamp must be between 0 and 86400 seconds.")
    folder=root/"references"; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(Path(item["name"]).stem+"_frame_"+str(int(timestamp*1000))+".jpg")
    if dest.exists(): dest=dest.with_name(dest.stem+"_"+uuid.uuid4().hex[:5]+".jpg")
    proc=subprocess.run([ffmpeg,"-y","-ss",str(timestamp),"-i",str(source),"-frames:v","1","-q:v","2",str(dest)],capture_output=True,text=True,timeout=180)
    if proc.returncode or not dest.exists(): raise RuntimeError((proc.stderr or "Could not extract frame.")[-700:])
    return {"frame":_register_output(root,data,dest,"reference-frame"),"message":"Frame saved as a new reference image."}

def _create_contact_sheet(args):
    root,data,item,source=_get_project_media(args["project_id"],args["media_id"])
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed.")
    interval=float(args.get("interval_seconds",4))
    if interval<1 or interval>120: raise ValueError("Interval must be between 1 and 120 seconds.")
    folder=root/"references"; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(Path(item["name"]).stem+"_contact_sheet.jpg")
    if dest.exists(): dest=dest.with_name(dest.stem+"_"+uuid.uuid4().hex[:5]+".jpg")
    vf=f"fps=1/{interval},scale=320:-2,tile=4x4"
    proc=subprocess.run([ffmpeg,"-y","-i",str(source),"-vf",vf,"-frames:v","1","-q:v","3",str(dest)],capture_output=True,text=True,timeout=900)
    if proc.returncode or not dest.exists(): raise RuntimeError((proc.stderr or "Could not create contact sheet.")[-700:])
    return {"contact_sheet":_register_output(root,data,dest,"contact-sheet"),"message":"Contact sheet saved as a reference image."}

def _create_proxy(args):
    root,data,item,source=_get_project_media(args["project_id"],args["media_id"])
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed.")
    folder=root/"media"/"generated"; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(Path(item["name"]).stem+"_proxy.mp4")
    if dest.exists(): dest=dest.with_name(dest.stem+"_"+uuid.uuid4().hex[:5]+".mp4")
    vf="scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2"
    proc=subprocess.run([ffmpeg,"-y","-i",str(source),"-map","0:v:0","-map","0:a?","-vf",vf,"-c:v","libx264","-preset","veryfast","-crf","26","-c:a","aac","-b:a","128k","-movflags","+faststart",str(dest)],capture_output=True,text=True,timeout=7200)
    if proc.returncode or not dest.exists(): raise RuntimeError((proc.stderr or "Could not create proxy.")[-900:])
    return {"proxy":_register_output(root,data,dest,"proxy-video"),"message":"A lower-resolution editing proxy was created. Original footage was not changed."}

def _trim_clip(args):
    root,data,item,source=_get_project_media(args["project_id"],args["media_id"])
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed.")
    start=float(args.get("start_seconds",0)); duration=float(args.get("duration_seconds",0))
    if start<0 or duration<0.5 or duration>3600 or start>86400: raise ValueError("Use a start time >= 0 and a duration between 0.5 and 3600 seconds.")
    folder=root/"media"/"generated"; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(Path(item["name"]).stem+f"_trim_{int(start)}s.mp4")
    if dest.exists(): dest=dest.with_name(dest.stem+"_"+uuid.uuid4().hex[:5]+".mp4")
    proc=subprocess.run([ffmpeg,"-y","-ss",str(start),"-i",str(source),"-t",str(duration),"-map","0:v:0","-map","0:a?","-c:v","libx264","-preset","veryfast","-crf","21","-c:a","aac","-movflags","+faststart",str(dest)],capture_output=True,text=True,timeout=3600)
    if proc.returncode or not dest.exists(): raise RuntimeError((proc.stderr or "Could not trim clip.")[-900:])
    return {"clip":_register_output(root,data,dest,"trimmed-clip"),"message":"Trimmed clip saved as a new file; source media was not changed."}

def _normalize_audio(args):
    root,data,item,source=_get_project_media(args["project_id"],args["media_id"])
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed.")
    folder=root/"media"/"audio"; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(Path(item["name"]).stem+"_normalized.wav")
    if dest.exists(): dest=dest.with_name(dest.stem+"_"+uuid.uuid4().hex[:5]+".wav")
    proc=subprocess.run([ffmpeg,"-y","-i",str(source),"-vn","-af","loudnorm=I=-16:TP=-1.5:LRA=11","-ar","48000","-ac","2","-c:a","pcm_s16le",str(dest)],capture_output=True,text=True,timeout=3600)
    if proc.returncode or not dest.exists(): raise RuntimeError((proc.stderr or "Could not normalize audio.")[-900:])
    return {"audio":_register_output(root,data,dest,"normalized-audio"),"message":"Normalized WAV audio saved as a new file."}

def _comfyui_request(path, payload=None, timeout=20):
    base=get_settings()["comfyui_url"]
    data=None if payload is None else json.dumps(payload).encode("utf-8")
    headers={"Accept":"application/json"}
    if data is not None: headers["Content-Type"]="application/json"
    req=urllib.request.Request(base+path,data=data,headers=headers)
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            raw=response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail=e.read().decode("utf-8","replace")[:700]
        raise RuntimeError("ComfyUI returned an error: "+detail)
    except Exception as e:
        raise RuntimeError("Cannot reach local ComfyUI at "+base+". Start ComfyUI with its local API enabled. "+str(e)[:250])

def _comfyui_status(_args):
    stats=_comfyui_request("/system_stats")
    queue=_comfyui_request("/queue")
    return {"online":True,"system":stats,"queue_running":len(queue.get("queue_running",[])),"queue_pending":len(queue.get("queue_pending",[]))}

def _list_comfyui_workflows(args):
    root,data=_project(args["project_id"])
    folder=root/"workflows"
    folder.mkdir(parents=True,exist_ok=True)
    files=[]
    for f in sorted(folder.glob("*.json")):
        try:
            obj=json.loads(f.read_text(encoding="utf-8"))
            prompt=obj.get("prompt",obj)
            valid=isinstance(prompt,dict) and bool(prompt) and all(isinstance(v,dict) and "class_type" in v for v in prompt.values())
            nodes=[{"node_id":str(k),"class_type":v.get("class_type"),"input_names":list((v.get("inputs") or {}).keys())} for k,v in prompt.items()] if valid else []
        except Exception: valid=False; nodes=[]
        files.append({"name":f.name,"api_format_valid":valid,"size_bytes":f.stat().st_size,"nodes":nodes})
    return {"workflows":files,"note":"Only ComfyUI API-format workflow JSON can be submitted."}

def _replace_placeholders(value, replacements):
    if isinstance(value,str):
        for key,repl in replacements.items(): value=value.replace(key,str(repl))
        return value
    if isinstance(value,list): return [_replace_placeholders(v,replacements) for v in value]
    if isinstance(value,dict): return {k:_replace_placeholders(v,replacements) for k,v in value.items()}
    return value

def _submit_comfyui_workflow(args):
    root,data=_project(args["project_id"])
    name=Path(str(args["workflow_name"])).name
    if not name.lower().endswith(".json"): name += ".json"
    if name != str(args["workflow_name"]): raise ValueError("Invalid workflow filename.")
    path=(root/"workflows"/name).resolve()
    if root not in path.parents or not path.is_file(): raise ValueError("Workflow not found in this project.")
    obj=json.loads(path.read_text(encoding="utf-8"))
    prompt=obj.get("prompt",obj)
    if not isinstance(prompt,dict) or not prompt or not all(isinstance(v,dict) and "class_type" in v for v in prompt.values()):
        raise ValueError("This is not a ComfyUI API-format workflow. Export it using ComfyUI's API format.")
    prompt=_replace_placeholders(prompt,{"{{PROMPT}}":args.get("prompt",""),"{{NEGATIVE_PROMPT}}":args.get("negative_prompt",""),"{{SEED}}":args.get("seed",-1)})
    overrides=args.get("overrides",{})
    if overrides and not isinstance(overrides,dict): raise ValueError("Overrides must map node IDs to input values.")
    for node_id,values in overrides.items():
        if node_id not in prompt or not isinstance(values,dict): raise ValueError("Invalid node override: "+str(node_id))
        inputs=prompt[node_id].get("inputs",{})
        for key,value in values.items():
            if key not in inputs: raise ValueError("Node "+str(node_id)+" has no input named "+str(key))
            if isinstance(value,(dict,list)): raise ValueError("Node input overrides must be simple values.")
            inputs[key]=value
    result=_comfyui_request("/prompt",{"prompt":prompt,"client_id":"videodirector-"+data["id"]},timeout=45)
    prompt_id=result.get("prompt_id")
    if not prompt_id: raise RuntimeError("ComfyUI did not return a prompt_id: "+json.dumps(result)[:500])
    return {"prompt_id":prompt_id,"number":result.get("number"),"message":"Workflow submitted to the local ComfyUI queue. Use get_comfyui_job to check progress and import outputs."}

def _get_comfyui_job(args):
    root,data=_project(args["project_id"])
    prompt_id=str(args["prompt_id"])
    if len(prompt_id)>100 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in prompt_id):
        raise ValueError("Invalid ComfyUI prompt ID.")
    history=_comfyui_request("/history/"+prompt_id,timeout=30)
    job=history.get(prompt_id)
    if not job:
        queue=_comfyui_request("/queue")
        def queued(row):
            if isinstance(row,list): return len(row)>1 and str(row[1])==prompt_id
            return isinstance(row,dict) and str(row.get("prompt_id",""))==prompt_id
        running=any(queued(x) for x in queue.get("queue_running",[]))
        pending=any(queued(x) for x in queue.get("queue_pending",[]))
        return {"prompt_id":prompt_id,"status":"running" if running else "pending" if pending else "not-found-or-expired"}
    outputs=job.get("outputs",{})
    saved=[]
    target=root/"media"/"generated"; target.mkdir(parents=True,exist_ok=True)
    for node in outputs.values():
        if not isinstance(node,dict): continue
        for kind in ("images","gifs","videos","audio"):
            for item in node.get(kind,[]) or []:
                if not isinstance(item,dict) or not item.get("filename"): continue
                filename=Path(str(item["filename"])).name
                if any(x.get("comfyui_prompt_id")==prompt_id and x.get("name")==filename for x in data.get("media",[])): continue
                query=urlencode({"filename":filename,"subfolder":str(item.get("subfolder","")),"type":str(item.get("type","output"))})
                request=urllib.request.Request(get_settings()["comfyui_url"]+"/view?"+query)
                dest=None
                try:
                    with urllib.request.urlopen(request,timeout=90) as response:
                        dest=target/(uuid.uuid4().hex[:8]+"_"+filename)
                        total=0
                        with dest.open("wb") as out:
                            while True:
                                chunk=response.read(1024*1024)
                                if not chunk: break
                                total+=len(chunk)
                                if total>2*1024*1024*1024: raise RuntimeError("Generated output exceeded 2 GB.")
                                out.write(chunk)
                    record={"id":uuid.uuid4().hex[:10],"name":filename,"relative_path":str(dest.relative_to(root)).replace("\\","/"),"size_bytes":dest.stat().st_size,"added_at":_now(),"metadata_status":"generated-by-comfyui","comfyui_prompt_id":prompt_id}
                    data.setdefault("media",[]).append(record); saved.append(record)
                except Exception as e:
                    try:
                        if dest is not None and dest.exists(): dest.unlink()
                    except Exception: pass
                    saved.append({"name":filename,"download_error":str(e)[:250]})
    data["updated_at"]=_now()
    (root/"project.json").write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf-8")
    return {"prompt_id":prompt_id,"status":"completed","outputs":saved,"message":"Generated files were copied into the project without modifying source media."}

def _upload_reference_to_comfyui(args):
    root,data=_project(args["project_id"])
    item=next((x for x in data.get("media",[]) if x.get("id")==args["media_id"]),None)
    if not item: raise ValueError("Reference media item not found.")
    source=(root/item["relative_path"]).resolve()
    if root not in source.parents or not source.is_file() or source.suffix.lower() not in {".png",".jpg",".jpeg",".webp"}:
        raise ValueError("Choose an imported image reference.")
    if source.stat().st_size>25*1024*1024: raise ValueError("Reference image must be 25 MB or smaller.")
    boundary="----VideoDirector"+uuid.uuid4().hex
    filename=source.name.replace('"',"_").replace("\\r","_").replace("\\n","_")
    head=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{filename}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode()
    body=head+source.read_bytes()+f"\r\n--{boundary}--\r\n".encode()
    req=urllib.request.Request(get_settings()["comfyui_url"]+"/upload/image?type=input&overwrite=true",data=body,headers={"Content-Type":"multipart/form-data; boundary="+boundary})
    try:
        with urllib.request.urlopen(req,timeout=90) as response: result=json.loads(response.read())
    except Exception as e: raise RuntimeError("Could not upload reference to ComfyUI: "+str(e)[:300])
    return {"uploaded":True,"name":result.get("name"),"subfolder":result.get("subfolder",""),"type":result.get("type","input"),"workflow_hint":"Use the returned image name as the image input override for the reference-image node."}


def _configured_file(settings, key, label, suffix=None):
    raw=str(settings.get(key,"")).strip()
    if not raw: raise RuntimeError(label+" is not configured in Settings.")
    path=Path(raw).expanduser().resolve()
    if not path.is_file(): raise RuntimeError(label+" file does not exist: "+str(path))
    if suffix and path.suffix.lower()!=suffix: raise RuntimeError(label+" must be a "+suffix+" file.")
    return path

def _generate_voice_line(args):
    root,data=_project(args["project_id"])
    text=str(args.get("text","")).strip()
    if not text or len(text)>3000: raise ValueError("Dialogue must contain between 1 and 3000 characters.")
    settings=get_settings()
    model=_configured_file(settings,"piper_model_path","Piper voice model",".onnx")
    py=str(settings.get("piper_python_path","")).strip() or (shutil.which("py") if getattr(sys,"frozen",False) else sys.executable)
    if not py: py=shutil.which("python")
    if not py: raise RuntimeError("Python is required to run Piper. Install piper-tts in the configured Python environment.")
    folder=root/"media"/"audio"/"generated"; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/("dialogue_"+uuid.uuid4().hex[:10]+".wav")
    cmd=[py,"-m","piper","-m",str(model),"-f",str(dest),"--",text]
    proc=subprocess.run(cmd,capture_output=True,text=True,timeout=900)
    if proc.returncode or not dest.is_file() or dest.stat().st_size<1000:
        dest.unlink(missing_ok=True)
        detail=(proc.stderr or proc.stdout or "Piper did not create an audio file.")[-900:]
        raise RuntimeError("Piper voice generation failed. Confirm piper-tts is installed for this Python and the selected voice model is valid. "+detail)
    record=_register_output(root,data,dest,"generated-dialogue-audio")
    return {"audio":record,"message":"Dialogue audio generated locally with the selected Piper voice model. No voice cloning was performed."}

def _lip_sync_with_musetalk(args):
    root,data=_project(args["project_id"])
    video_root,video_data,video_item,video_source=_get_project_media(args["project_id"],args["video_media_id"])
    audio_root,audio_data,audio_item,audio_source=_get_project_media(args["project_id"],args["audio_media_id"])
    if video_source.suffix.lower() not in {".mp4",".mov",".mkv",".webm",".avi",".m4v"}: raise ValueError("Lip-sync input must be a video file.")
    if audio_source.suffix.lower() not in {".wav",".mp3",".m4a",".aac",".flac"}: raise ValueError("Lip-sync input must be an audio file.")
    settings=get_settings()
    def cfg_path(key,label,directory=False):
        raw=str(settings.get(key,"")).strip()
        if not raw: raise RuntimeError(label+" is not configured in Settings.")
        path=Path(raw).expanduser().resolve()
        if directory and not path.is_dir(): raise RuntimeError(label+" folder does not exist: "+str(path))
        if not directory and not path.is_file(): raise RuntimeError(label+" file does not exist: "+str(path))
        return path
    repo=cfg_path("musetalk_dir","MuseTalk source folder",True)
    py=cfg_path("musetalk_python","MuseTalk Python executable")
    unet=cfg_path("musetalk_unet","MuseTalk v1.5 UNet weights")
    unet_config=cfg_path("musetalk_unet_config","MuseTalk UNet config")
    whisper=cfg_path("musetalk_whisper_dir","MuseTalk Whisper model folder",True)
    if not (repo/"scripts"/"inference.py").is_file(): raise RuntimeError("MuseTalk source is missing scripts/inference.py.")
    if not (repo/"musetalk").is_dir(): raise RuntimeError("MuseTalk source folder is incomplete. Follow its upstream installation instructions.")
    work_name="vd_job_"+uuid.uuid4().hex[:10]
    work=repo/work_name
    work.mkdir(parents=True,exist_ok=False)
    result_dir=work/"results"
    try:
        # Use generated, shell-safe relative filenames because upstream inference invokes FFmpeg internally.
        safe_video=work/("input_video"+video_source.suffix.lower())
        safe_audio=work/("input_audio"+audio_source.suffix.lower())
        shutil.copy2(video_source,safe_video); shutil.copy2(audio_source,safe_audio)
        config=work/"inference.yaml"
        config.write_text("task_0:\n  video_path: \""+work_name+"/input_video"+video_source.suffix.lower()+"\"\n  audio_path: \""+work_name+"/input_audio"+audio_source.suffix.lower()+"\"\n",encoding="utf-8")
        cmd=[str(py),"-m","scripts.inference","--inference_config",str(config.relative_to(repo)),
             "--result_dir",str(result_dir.relative_to(repo)),"--unet_model_path",str(unet),
             "--unet_config",str(unet_config),"--whisper_dir",str(whisper),"--version","v15",
             "--batch_size","2","--use_float16","--output_vid_name","lip_synced.mp4"]
        proc=subprocess.run(cmd,cwd=str(repo),capture_output=True,text=True,timeout=14400)
        output=result_dir/"v15"/"lip_synced.mp4"
        if proc.returncode or not output.is_file() or output.stat().st_size<1000:
            detail=(proc.stderr or proc.stdout or "MuseTalk did not produce an output video.")[-1400:]
            raise RuntimeError("MuseTalk inference failed. Check its separate Python environment, model weights, FFmpeg and GPU compatibility. "+detail)
        dest=root/"media"/"generated"/("lipsync_"+uuid.uuid4().hex[:10]+".mp4")
        dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(output,dest)
        record=_register_output(root,data,dest,"musetalk-lip-synced-video")
        return {"video":record,"message":"MuseTalk lip-sync finished. The source clip and audio were not modified."}
    finally:
        shutil.rmtree(work,ignore_errors=True)

def _assemble_episode(args):
    root,data=_project(args["project_id"])
    ids=args.get("video_media_ids",[])
    audio_ids=args.get("audio_media_ids",[])
    if not isinstance(ids,list) or not 1<=len(ids)<=80: raise ValueError("Provide 1 to 80 video media IDs in episode order.")
    if audio_ids and (not isinstance(audio_ids,list) or len(audio_ids)!=len(ids)):
        raise ValueError("Provide either no separate audio list or exactly one audio media ID per video clip.")
    videos=[_get_project_media(args["project_id"],mid)[3] for mid in ids]
    audios=[_get_project_media(args["project_id"],mid)[3] for mid in audio_ids] if audio_ids else []
    if any(p.suffix.lower() not in {".mp4",".mov",".mkv",".webm",".avi",".m4v"} for p in videos):
        raise ValueError("Every episode clip must be a video file.")
    if any(p.suffix.lower() not in {".wav",".mp3",".m4a",".aac",".flac"} for p in audios):
        raise ValueError("Every dialogue audio item must be an audio file.")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed or not available on PATH.")
    folder=root/"exports"; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/("episode_"+datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid.uuid4().hex[:4]+".mp4")
    with tempfile.TemporaryDirectory(prefix="vd_episode_") as temp:
        temp_path=Path(temp)
        video_list=temp_path/"videos.txt"
        def concat_line(path):
            value=str(path.resolve()).replace("\\","/")
            value=value.replace("'","'\\\\''")
            return "file '"+value+"'"
        video_list.write_text("\n".join(concat_line(p) for p in videos)+"\n",encoding="utf-8")
        if audios:
            audio_list=temp_path/"audio.txt"
            audio_list.write_text("\n".join(concat_line(p) for p in audios)+"\n",encoding="utf-8")
            joined_audio=temp_path/"dialogue.wav"
            ap=subprocess.run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(audio_list),"-c:a","pcm_s16le",str(joined_audio)],capture_output=True,text=True,timeout=7200)
            if ap.returncode or not joined_audio.is_file(): raise RuntimeError("Could not concatenate dialogue audio: "+(ap.stderr or "")[-800:])
            proc=subprocess.run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(video_list),"-i",str(joined_audio),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","veryfast","-crf","20","-af","apad","-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(dest)],capture_output=True,text=True,timeout=14400)
        else:
            proc=subprocess.run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(video_list),"-c:v","libx264","-preset","veryfast","-crf","20","-c:a","aac","-b:a","192k","-movflags","+faststart",str(dest)],capture_output=True,text=True,timeout=14400)
        if proc.returncode or not dest.is_file() or dest.stat().st_size<1000:
            dest.unlink(missing_ok=True)
            raise RuntimeError("FFmpeg episode export failed. Ensure clips have compatible streams and codecs. "+(proc.stderr or "")[-1200:])
    record=_register_output(root,data,dest,"final-episode-export")
    return {"export":record,"message":"Episode assembled in the supplied order. Original clips and audio were not changed."}



def _mux_audio_to_video(args):
    root,data,video_item,video_source=_get_project_media(args["project_id"],args["video_media_id"])
    audio_root,audio_data,audio_item,audio_source=_get_project_media(args["project_id"],args["audio_media_id"])
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is required to attach dialogue audio.")
    dest=root/"media"/"generated"/("dialogue_video_"+uuid.uuid4().hex[:10]+".mp4")
    dest.parent.mkdir(parents=True,exist_ok=True)
    proc=subprocess.run([ffmpeg,"-y","-i",str(video_source),"-i",str(audio_source),"-map","0:v:0","-map","1:a:0","-c:v","copy","-af","apad","-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(dest)],capture_output=True,text=True,timeout=7200)
    if proc.returncode or not dest.is_file() or dest.stat().st_size<1000:
        dest.unlink(missing_ok=True)
        raise RuntimeError("Could not attach dialogue audio to the generated scene. "+(proc.stderr or "")[-900:])
    return _register_output(root,data,dest,"video-with-dialogue-audio")

def _render_episode(args):
    root,data=_project(args["project_id"])
    shot_path=root/"scripts"/"shotlist.json"
    shotlist=_read(shot_path,None)
    if not shotlist or not shotlist.get("scenes"): raise RuntimeError("This project has no saved shot list. Ask Qwen to create and save the episode scenes first.")
    workflow_name=Path(str(args.get("workflow_name",""))).name
    if not workflow_name.lower().endswith(".json"): workflow_name += ".json"
    workflow_path=(root/"workflows"/workflow_name).resolve()
    if root not in workflow_path.parents or not workflow_path.is_file(): raise RuntimeError("Import a ComfyUI API-format video-generation workflow into this project first.")
    settings=get_settings()
    _configured_file(settings,"piper_model_path","Piper voice model",".onnx")
    _comfyui_status({})
    max_wait=int(args.get("max_wait_minutes",180))
    if max_wait<1 or max_wait>360: raise ValueError("max_wait_minutes must be between 1 and 360.")
    characters=_read(root/"characters.json",[])
    by_name={c.get("name","").casefold():c for c in characters}
    try:
        graph=json.loads(workflow_path.read_text(encoding="utf-8"))
        graph=graph.get("prompt",graph)
    except Exception as e: raise RuntimeError("Could not read the selected ComfyUI workflow: "+str(e)[:250])
    if not isinstance(graph,dict): raise RuntimeError("The selected workflow is not a ComfyUI API graph.")
    image_nodes=[str(k) for k,v in graph.items() if isinstance(v,dict) and v.get("class_type")=="LoadImage" and isinstance(v.get("inputs"),dict) and "image" in v["inputs"]]
    run_id=uuid.uuid4().hex[:12]
    manifest={"run_id":run_id,"status":"running","workflow":workflow_name,"scenes":[],"started_at":_now()}
    manifest_path=root/"production.json"
    def save_manifest():
        manifest["updated_at"]=_now()
        manifest_path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    save_manifest()
    final_ids=[]
    try:
        for index,scene in enumerate(shotlist["scenes"],1):
            names=scene.get("characters",[])
            profiles=[]
            for name in names:
                profile=by_name.get(str(name).casefold())
                if not profile: raise RuntimeError("Scene "+str(index)+" references a missing character profile: "+str(name))
                refs=profile.get("reference_media_ids",[])
                if not refs: raise RuntimeError("Character "+str(name)+" has no reference image. Import a reference image and add its media ID to the character profile.")
                profiles.append(profile)
            if len(profiles)!=len(image_nodes):
                raise RuntimeError("Scene "+str(index)+" has "+str(len(profiles))+" character(s), but the workflow has "+str(len(image_nodes))+" LoadImage reference node(s). Use a workflow with exactly one connected reference-image input per character.")
            prompt_parts=["Create one video shot for this episode. Preserve character identities from their reference images."]
            for profile in profiles:
                prompt_parts.append("CHARACTER "+profile.get("name","")+": "+profile.get("fixed_identity",profile.get("visual_description","")))
            prompt_parts += [
                "EVENT: "+str(scene.get("event","")),
                "LOCATION: "+str(scene.get("location","")),
                "OUTFIT CHANGES: "+str(scene.get("outfit_changes","")),
                "ACTION: "+str(scene.get("action","")),
                "CAMERA: "+str(scene.get("camera_notes","")),
                "SCENE TITLE: "+str(scene.get("title",""))
            ]
            overrides={}
            for profile,node_id in zip(profiles,image_nodes):
                ref_id=profile["reference_media_ids"][0]
                uploaded=_upload_reference_to_comfyui({"project_id":args["project_id"],"media_id":ref_id})
                overrides[node_id]={"image":uploaded["name"]}
            submitted=_submit_comfyui_workflow({
                "project_id":args["project_id"],"workflow_name":workflow_name,
                "prompt":"\n".join(prompt_parts),
                "negative_prompt":"different character identity, face drift, extra characters, deformed face, inconsistent costume",
                "seed":index,"overrides":overrides
            })
            prompt_id=submitted["prompt_id"]
            deadline=time.monotonic()+max_wait*60
            completed=False
            while time.monotonic()<deadline:
                history=_comfyui_request("/history/"+prompt_id,timeout=30)
                job=history.get(prompt_id)
                if job:
                    status=job.get("status",{})
                    if status.get("status_str")=="error":
                        raise RuntimeError("ComfyUI generation failed for scene "+str(index)+": "+json.dumps(status)[:700])
                    if status.get("completed") or status.get("status_str")=="success" or job.get("outputs"):
                        completed=True
                        break
                time.sleep(5)
            if not completed: raise RuntimeError("Timed out waiting for ComfyUI scene "+str(index)+". Job ID: "+prompt_id)
            downloaded=_get_comfyui_job({"project_id":args["project_id"],"prompt_id":prompt_id})
            video_record=next((x for x in downloaded.get("outputs",[]) if x.get("id") and Path(x.get("name","")).suffix.lower() in {".mp4",".mov",".mkv",".webm"}),None)
            if not video_record: raise RuntimeError("ComfyUI completed scene "+str(index)+" but the workflow did not produce a video file. Use a video-output workflow, not an image-only workflow.")
            scene_clip=video_record
            dialogue=str(scene.get("dialogue","")).strip()
            audio_record=None
            if dialogue:
                generated=_generate_voice_line({"project_id":args["project_id"],"text":dialogue})
                audio_record=generated["audio"]
                muse_keys=("musetalk_dir","musetalk_python","musetalk_unet","musetalk_unet_config","musetalk_whisper_dir")
                muse_ready=all(bool(settings.get(k)) and Path(settings[k]).exists() for k in muse_keys)
                if muse_ready:
                    synced=_lip_sync_with_musetalk({"project_id":args["project_id"],"video_media_id":scene_clip["id"],"audio_media_id":audio_record["id"]})
                    scene_clip=synced["video"]
                else:
                    muxed=_mux_audio_to_video({"project_id":args["project_id"],"video_media_id":scene_clip["id"],"audio_media_id":audio_record["id"]})
                    scene_clip=muxed
            final_ids.append(scene_clip["id"])
            manifest["scenes"].append({
                "scene_number":index,"title":scene.get("title",""),"comfyui_prompt_id":prompt_id,
                "video_media_id":video_record["id"],"audio_media_id":audio_record.get("id") if audio_record else None,
                "final_scene_media_id":scene_clip["id"],"status":"completed",
                "lip_sync":"completed" if dialogue and all(bool(settings.get(k)) for k in ("musetalk_dir","musetalk_python","musetalk_unet","musetalk_unet_config","musetalk_whisper_dir")) else "not-configured" if dialogue else "not-needed"
            })
            save_manifest()
        exported=_assemble_episode({"project_id":args["project_id"],"video_media_ids":final_ids})
        manifest["status"]="completed"; manifest["export_media_id"]=exported["export"]["id"]; manifest["export_path"]=exported["export"]["relative_path"]
        save_manifest()
        return {"status":"completed","run_id":run_id,"scene_count":len(final_ids),"export":exported["export"],"manifest":"production.json","message":"The episode was generated, voiced, lip-synced where configured, and assembled. Review the export before publishing."}
    except Exception as e:
        manifest["status"]="failed"; manifest["error"]=str(e)[:1200]
        save_manifest()
        raise


def _tool_status_call(_args):
    return {"tools":_tool_status()}

def _probe_media(args):
    p,d=_project(args["project_id"])
    item=next((x for x in d.get("media",[]) if x.get("id")==args["media_id"]),None)
    if not item: raise ValueError("Media item not found")
    path=(p/item["relative_path"]).resolve()
    if p not in path.parents or not path.is_file(): raise ValueError("Media path is invalid")
    ffprobe=shutil.which("ffprobe")
    if not ffprobe: return {"error":"FFprobe is not installed. Install FFmpeg to enable media inspection."}
    proc=subprocess.run([ffprobe,"-v","error","-show_format","-show_streams","-of","json",str(path)],capture_output=True,text=True,timeout=45)
    if proc.returncode: raise RuntimeError(proc.stderr[-500:])
    return {"file":item["name"],"metadata":json.loads(proc.stdout)}

def _extract_audio(args):
    p,d=_project(args["project_id"])
    item=next((x for x in d.get("media",[]) if x.get("id")==args["media_id"]),None)
    if not item: raise ValueError("Media item not found")
    source=(p/item["relative_path"]).resolve()
    if p not in source.parents or not source.is_file(): raise ValueError("Media path is invalid")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed.")
    dest=p/"media"/"audio"/(Path(item["name"]).stem+"_audio.wav")
    if dest.exists(): dest=dest.with_name(dest.stem+"_"+uuid.uuid4().hex[:6]+".wav")
    proc=subprocess.run([ffmpeg,"-y","-i",str(source),"-vn","-acodec","pcm_s16le","-ar","16000","-ac","1",str(dest)],capture_output=True,text=True,timeout=3600)
    if proc.returncode: raise RuntimeError(proc.stderr[-900:])
    record={"id":uuid.uuid4().hex[:10],"name":dest.name,"relative_path":str(dest.relative_to(p)).replace("\\","/"),"size_bytes":dest.stat().st_size,"added_at":_now(),"metadata_status":"audio-extracted"}
    d.setdefault("media",[]).append(record); d["updated_at"]=_now()
    (p/"project.json").write_text(json.dumps(d,indent=2),encoding="utf-8")
    return {"created":record,"message":"Audio extracted to a new WAV file. Original media was not changed."}

def _transcribe(args):
    p,d=_project(args["project_id"])
    item=next((x for x in d.get("media",[]) if x.get("id")==args["media_id"]),None)
    if not item: raise ValueError("Media item not found")
    source=(p/item["relative_path"]).resolve()
    if p not in source.parents or not source.is_file(): raise ValueError("Media path is invalid")
    model_name=args.get("model_size","small")
    if model_name not in {"tiny","base","small","medium"}: model_name="small"
    dest=p/"subtitles"/(Path(item["name"]).stem+".srt")
    if dest.exists(): dest=dest.with_name(dest.stem+"_"+uuid.uuid4().hex[:6]+".srt")
    worker=Path(__file__).resolve().parents[1]/"scripts"/"transcribe.py"
    if not worker.is_file(): raise RuntimeError("Transcription worker is missing from the installation.")
    if getattr(sys,"frozen",False):
        py=shutil.which("py") or shutil.which("python")
        if not py: raise RuntimeError("Install Python 3 and faster-whisper to enable local transcription.")
        cmd=[py,"-3",str(worker),str(source),model_name,str(dest)] if Path(py).name.lower()=="py.exe" or Path(py).name.lower()=="py" else [py,str(worker),str(source),model_name,str(dest)]
    else:
        cmd=[sys.executable,str(worker),str(source),model_name,str(dest)]
    proc=subprocess.run(cmd,capture_output=True,text=True,timeout=7200)
    if proc.returncode: raise RuntimeError((proc.stderr or proc.stdout)[-1000:])
    try: result=json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception: raise RuntimeError("Transcription worker returned an invalid result: "+proc.stdout[-500:])
    result["subtitle_file"]=str(dest.relative_to(p)).replace("\\","/")
    return result

def _detect_scenes(args):
    p,d=_project(args["project_id"])
    item=next((x for x in d.get("media",[]) if x.get("id")==args["media_id"]),None)
    if not item: raise ValueError("Media item not found")
    source=(p/item["relative_path"]).resolve()
    if p not in source.parents or not source.is_file(): raise ValueError("Media path is invalid")
    exe=shutil.which("scenedetect")
    if not exe: raise RuntimeError("PySceneDetect is not installed. Install the optional AI tools.")
    proc=subprocess.run([exe,"-i",str(source),"detect-content","-t","27.0","list-scenes","-o",str(p/"logs")],capture_output=True,text=True,timeout=1800)
    if proc.returncode: raise RuntimeError(proc.stderr[-700:])
    return {"message":"Scene detection finished. CSV output is saved in the project's logs folder.","output":proc.stdout[-3000:]}

def _open_tool(args):
    key=args["tool_id"]
    allowed={"opencut","opencut-classic","opendub","voicestudio","ltx-desktop","comfyui","musetalk"}
    if key not in allowed: raise ValueError("Tool is not in the allowlist")
    base=Path(__file__).resolve().parents[1]
    paths={"opencut":"tools/opencut","opencut-classic":"tools/opencut-classic","opendub":"tools/opendub","voicestudio":"tools/voicestudio","ltx-desktop":"tools/ltx-desktop","comfyui":"tools/optional/ComfyUI","musetalk":"tools/optional/MuseTalk"}
    env="VD_LAUNCH_"+key.upper().replace("-","_"); cmd=os.environ.get(env)
    path=base/paths[key]
    if cmd:
        subprocess.Popen(cmd,shell=True,cwd=str(path if path.exists() else base))
        return {"message":"Configured application launch started."}
    if not path.exists(): return {"message":"Tool is not installed yet. Run scripts/install-ai-tools.bat for optional tools."}
    if os.name=="nt": os.startfile(str(path))
    elif os.sys.platform=="darwin": subprocess.Popen(["open",str(path)])
    else: subprocess.Popen(["xdg-open",str(path)])
    return {"message":"Opened the tool's source folder. Build/install it using its upstream instructions."}

TOOL_DEFS=[
 {"type":"function","function":{"name":"list_projects","description":"List all local video projects and their media counts.","parameters":{"type":"object","properties":{},"required":[]}}},
 {"type":"function","function":{"name":"get_project_details","description":"Read a project's notes, workflow status and imported media. Use the project ID from list_projects.","parameters":{"type":"object","properties":{"project_id":{"type":"string"}},"required":["project_id"]}}},
 {"type":"function","function":{"name":"get_tool_status","description":"Check which local editing, voice, AI, transcription and scene tools are installed and reachable.","parameters":{"type":"object","properties":{},"required":[]}}},
 {"type":"function","function":{"name":"inspect_media","description":"Read technical metadata for one imported project media item using FFprobe.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"}},"required":["project_id","media_id"]}}},
 {"type":"function","function":{"name":"extract_audio","description":"Extract a WAV audio track from an imported video into the project. This creates a new file and never overwrites the original.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"}},"required":["project_id","media_id"]}}},
 {"type":"function","function":{"name":"transcribe_media","description":"Transcribe an imported media file locally with faster-whisper and save an SRT subtitle file. Requires faster-whisper to be installed.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"},"model_size":{"type":"string","enum":["tiny","base","small","medium"]}},"required":["project_id","media_id"]}}},
 {"type":"function","function":{"name":"detect_scenes","description":"Detect scene boundaries in an imported video and save a report. Requires PySceneDetect and FFmpeg.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"}},"required":["project_id","media_id"]}}},

 {"type":"function","function":{"name":"list_characters","description":"List character bible profiles for a project. Use these to keep the same character identity between scenes.","parameters":{"type":"object","properties":{"project_id":{"type":"string"}},"required":["project_id"]}}},
 {"type":"function","function":{"name":"create_character_profile","description":"Create or update a project character bible. Preserve fixed_identity between scenes; outfits and scene events can vary. For real people, only proceed when the user confirms permission to use the likeness.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"name":{"type":"string"},"visual_description":{"type":"string"},"fixed_identity":{"type":"string"},"default_outfit":{"type":"string"},"voice_notes":{"type":"string"},"reference_media_ids":{"type":"array","items":{"type":"string"}},"consent_confirmed":{"type":"boolean"}},"required":["project_id","name","visual_description","fixed_identity","consent_confirmed"]}}},
 {"type":"function","function":{"name":"save_shot_list","description":"Save a shot list for a project. Each scene can change event, location, outfit and action while preserving the fixed identity of existing character profiles.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"scenes":{"type":"array","items":{"type":"object","properties":{"title":{"type":"string"},"event":{"type":"string"},"location":{"type":"string"},"characters":{"type":"array","items":{"type":"string"}},"outfit_changes":{"type":"string"},"action":{"type":"string"},"dialogue":{"type":"string"},"camera_notes":{"type":"string"}},"required":["title","event","characters","action"]}}},"required":["project_id","scenes"]}}},


 {"type":"function","function":{"name":"extract_frame","description":"Extract one frame from an imported video at a timestamp and save it as a character/reference image.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"},"timestamp_seconds":{"type":"number"}},"required":["project_id","media_id","timestamp_seconds"]}}},
 {"type":"function","function":{"name":"create_contact_sheet","description":"Create a 4 by 4 contact sheet from an imported video at a chosen interval for visual review and continuity checks.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"},"interval_seconds":{"type":"number"}},"required":["project_id","media_id"]}}},
 {"type":"function","function":{"name":"create_proxy","description":"Create a 720p editing proxy from an imported video without changing the original.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"}},"required":["project_id","media_id"]}}},
 {"type":"function","function":{"name":"trim_clip","description":"Create a new trimmed MP4 from an imported clip using start and duration seconds. Never overwrites the original.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"},"start_seconds":{"type":"number"},"duration_seconds":{"type":"number"}},"required":["project_id","media_id","start_seconds","duration_seconds"]}}},
 {"type":"function","function":{"name":"normalize_audio","description":"Create a new loudness-normalized WAV audio file from imported audio or video.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"}},"required":["project_id","media_id"]}}},
 {"type":"function","function":{"name":"comfyui_status","description":"Check the local ComfyUI API and queue status.","parameters":{"type":"object","properties":{},"required":[]}}},
 {"type":"function","function":{"name":"list_comfyui_workflows","description":"List saved ComfyUI API-format workflow JSON files in the active project.","parameters":{"type":"object","properties":{"project_id":{"type":"string"}},"required":["project_id"]}}},
 {"type":"function","function":{"name":"upload_reference_to_comfyui","description":"Upload an imported project character reference image to the local ComfyUI input folder. Use only images the user owns or has permission to use.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"media_id":{"type":"string"}},"required":["project_id","media_id"]}}},
 {"type":"function","function":{"name":"submit_comfyui_workflow","description":"Submit a saved ComfyUI API-format workflow to the local generation queue. The workflow can contain {{PROMPT}}, {{NEGATIVE_PROMPT}} and {{SEED}} placeholders. Node overrides must use existing node IDs and input names.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"workflow_name":{"type":"string"},"prompt":{"type":"string"},"negative_prompt":{"type":"string"},"seed":{"type":"integer"},"overrides":{"type":"object"}},"required":["project_id","workflow_name","prompt"]}}},
 {"type":"function","function":{"name":"get_comfyui_job","description":"Check a local ComfyUI job and copy finished image/video/audio outputs into the project.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"prompt_id":{"type":"string"}},"required":["project_id","prompt_id"]}}},
 {"type":"function","function":{"name":"generate_voice_line","description":"Generate one local dialogue WAV file using the configured Piper voice model. This is ordinary TTS, not voice cloning.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"text":{"type":"string"}},"required":["project_id","text"]}}},
 {"type":"function","function":{"name":"musetalk_lip_sync","description":"Run the configured local MuseTalk v1.5 inference environment on one imported video and one imported dialogue audio file, then save the lip-synced MP4 into the project.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"video_media_id":{"type":"string"},"audio_media_id":{"type":"string"}},"required":["project_id","video_media_id","audio_media_id"]}}},
 {"type":"function","function":{"name":"render_episode","description":"Run the saved episode shot list through ComfyUI video generation, Piper dialogue, MuseTalk lip-sync when configured (otherwise audio muxing), and FFmpeg episode export. Requires one character reference image per character and a video-output API workflow with one connected LoadImage node per character.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"workflow_name":{"type":"string"},"max_wait_minutes":{"type":"integer"}},"required":["project_id","workflow_name"]}}},
 {"type":"function","function":{"name":"assemble_episode","description":"Assemble imported video clips in the supplied order into a final MP4 with FFmpeg. Optionally supply one dialogue audio file per clip in the same order.","parameters":{"type":"object","properties":{"project_id":{"type":"string"},"video_media_ids":{"type":"array","items":{"type":"string"}},"audio_media_ids":{"type":"array","items":{"type":"string"}}},"required":["project_id","video_media_ids"]}}},
 {"type":"function","function":{"name":"open_tool","description":"Open one of the installed editor, dubbing, voice or generation tools. This only opens a configured app or source folder; it does not silently install software.","parameters":{"type":"object","properties":{"tool_id":{"type":"string","enum":["opencut","opencut-classic","opendub","voicestudio","ltx-desktop","comfyui","musetalk"]}},"required":["tool_id"]}}}
]
FUNCTIONS={"list_projects":_project_list,"get_project_details":_project_details,"get_tool_status":_tool_status_call,
           "inspect_media":_probe_media,"extract_audio":_extract_audio,"transcribe_media":_transcribe,
           "detect_scenes":_detect_scenes,"open_tool":_open_tool,"list_characters":_list_characters,"create_character_profile":_create_character,"save_shot_list":_save_shot_list,"extract_frame":_extract_frame,"create_contact_sheet":_create_contact_sheet,"create_proxy":_create_proxy,"trim_clip":_trim_clip,"normalize_audio":_normalize_audio,"comfyui_status":_comfyui_status,"list_comfyui_workflows":_list_comfyui_workflows,"upload_reference_to_comfyui":_upload_reference_to_comfyui,"submit_comfyui_workflow":_submit_comfyui_workflow,"get_comfyui_job":_get_comfyui_job,"generate_voice_line":_generate_voice_line,"musetalk_lip_sync":_lip_sync_with_musetalk,"assemble_episode":_assemble_episode,"render_episode":_render_episode}

def _call_ollama(messages, model, url):
    payload={"model":model,"messages":messages,"tools":TOOL_DEFS,"stream":False,"options":{"temperature":0.25}}
    req=urllib.request.Request(url+"/api/chat",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=240) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail=e.read().decode("utf-8","replace")[:700]
        raise RuntimeError("Ollama error: "+detail)
    except Exception as e: raise RuntimeError("Cannot reach Ollama at "+url+". Start Ollama and load a Qwen model. "+str(e)[:250])

def list_chats():
    CHATS.mkdir(parents=True,exist_ok=True); rows=[]
    for f in sorted(CHATS.glob("*.json"),key=lambda x:x.stat().st_mtime,reverse=True):
        d=_read(f,{})
        if d: rows.append({"id":d.get("id",f.stem),"title":d.get("title","New chat"),"updated_at":d.get("updated_at")})
    return rows

def get_chat(chat_id):
    if not chat_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in chat_id): raise ValueError("Invalid chat id")
    d=_read(CHATS/(chat_id+".json"),None)
    if d is None: raise ValueError("Chat not found")
    return d

def new_chat():
    CHATS.mkdir(parents=True,exist_ok=True); cid=uuid.uuid4().hex[:14]
    d={"id":cid,"title":"New chat","created_at":_now(),"updated_at":_now(),"messages":[]}
    (CHATS/(cid+".json")).write_text(json.dumps(d,indent=2),encoding="utf-8")
    return d

def chat(chat_id, text, project_id=None):
    if not isinstance(text,str) or not text.strip(): raise ValueError("Write a message first.")
    if len(text)>12000: raise ValueError("Message is too long.")
    d=get_chat(chat_id)
    settings=get_settings(); model=settings["model"]; url=settings["ollama_url"]
    if not model: raise ValueError("Choose an Ollama model in Settings.")
    user={"role":"user","content":text.strip(),"created_at":_now()}
    d["messages"].append(user)
    if d["title"]=="New chat": d["title"]=text.strip()[:54]+("…" if len(text)>54 else "")
    system=("You are VideoDirector AI, the autonomous local-first episode director. Reply in the user's language. "
      "You are responsible for planning and executing the production workflow, not merely describing steps. Use the available tools and report actual results. "
      "Never claim success unless the relevant tool returned success. Prefer safe, non-destructive actions and never overwrite original media. Never send media to external services. "
      "For a request to make a new episode with the same characters, treat it as a NEW episode in the active project: do not recreate or rename existing characters. "
      "Start by calling get_project_details and list_characters to read the character bible, reference media IDs, and prior shot list. Call list_comfyui_workflows and get_tool_status to inspect available production capabilities. "
      "Reuse the existing character profiles and reference images. Keep fixed_identity, visual_description, and voice_notes unchanged. Change only episode-specific story, outfits, setting, actions, camera direction, and dialogue. "
      "Write a coherent episode with a beginning, middle, and ending. Plan 3-8 scenes by default unless the user specifies otherwise. Every scene must name only existing characters and include title, event, location, outfit_changes, action, camera_notes, and dialogue when appropriate. "
      "Then call save_shot_list with the complete plan. After it succeeds, choose an available API-format ComfyUI workflow that can output video. If there is exactly one valid workflow, use it; if several exist, inspect their node information and choose the matching video workflow. If the correct workflow cannot be identified, ask only for the missing workflow choice. "
      "Before rendering, verify every used character has at least one valid reference image, ComfyUI is online, Piper has a configured .onnx voice model, and FFmpeg is available. MuseTalk is optional: use it when fully configured; otherwise clearly mark that dialogue audio will be attached without lip-sync. "
      "When prerequisites are ready, call render_episode automatically. Do not stop after writing the shot list. If a prerequisite is missing, save the plan and explain the exact missing setup without pretending that rendering happened. "
      "The render tool currently uses one configured Piper voice for all dialogue lines; do not promise separate character voices. Reference images improve identity consistency but cannot guarantee identical characters. "
      "For individual dialogue use generate_voice_line. For a separate imported video/audio pair use musetalk_lip_sync. For existing clips use assemble_episode. "
      "ComfyUI reference images only work when the selected workflow's LoadImage nodes are actually connected to suitable reference-conditioning nodes. Never assume an arbitrary LoadImage node guarantees character consistency. "
      "Ask for permission before using a real person's likeness or voice. Use only images and voices the user owns or has permission to use.");
    context=""
    if project_id:
        try:
            pr,pd=_project(project_id)
            context=" Current active project: "+str(pd.get("name"))+" (project_id="+str(project_id)+"). Media: "+json.dumps(pd.get("media",[]),ensure_ascii=False)[:5000]+". Character profiles: "+json.dumps(_read(pr/"characters.json",[]),ensure_ascii=False)[:4000]+". Use this project unless the user asks otherwise."
        except Exception: context=" Active project ID supplied but could not be loaded."
    messages=[{"role":"system","content":system+context}]
    for m in d["messages"][-24:]:
        messages.append({"role":m["role"],"content":m.get("content","")})
    calls=[]
    for _ in range(MAX_TOOL_ROUNDS):
        result=_call_ollama(messages,model,url); msg=result.get("message",{})
        calls_found=msg.get("tool_calls") or []
        if not calls_found:
            answer=msg.get("content","").strip() or "The model returned an empty response."
            d["messages"].append({"role":"assistant","content":answer,"created_at":_now(),"tool_calls":calls})
            d["updated_at"]=_now()
            (CHATS/(chat_id+".json")).write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding="utf-8")
            return {"chat":d,"answer":answer,"tool_calls":calls}
        messages.append(msg)
        for call in calls_found:
            fn=call.get("function",{}); name=fn.get("name"); args=fn.get("arguments") or {}
            if isinstance(args,str):
                try: args=json.loads(args)
                except Exception: args={}
            try:
                if name not in FUNCTIONS: raise ValueError("Unknown tool")
                output=FUNCTIONS[name](args)
                tool_result={"ok":True,"result":output}
            except Exception as e:
                tool_result={"ok":False,"error":str(e)[:900]}
            calls.append({"name":name,"arguments":args,"result":tool_result})
            messages.append({"role":"tool","content":json.dumps(tool_result,ensure_ascii=False)})
    answer="I reached the tool-call limit for this message. The completed tool results are shown above; ask me to continue."
    d["messages"].append({"role":"assistant","content":answer,"created_at":_now(),"tool_calls":calls})
    d["updated_at"]=_now()
    (CHATS/(chat_id+".json")).write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding="utf-8")
    return {"chat":d,"answer":answer,"tool_calls":calls}