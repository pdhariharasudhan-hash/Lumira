"""Visible, owned local notes companion. The IPC protocol is not a shell."""
import json
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk

MAX_TEXT = 8000

def main():
    root = tk.Tk()
    root.title("Lumira Notes Companion")
    root.geometry("520x380")
    header = ttk.Label(root, text="Lumira Notes Companion - local scratchpad")
    header.pack(padx=12, pady=8)
    editor = tk.Text(root, name="notes", wrap="word", height=8)
    editor.pack(fill="both", expand=True, padx=12)
    status = ttk.Label(root, name="status", text="Words: 0")
    def text():
        return editor.get("1.0", "end-1c")
    def count():
        status.configure(text="Words: " + str(len(text().split())))
    button = ttk.Button(root, name="count", text="Count words", command=count)
    button.pack(pady=5)
    status.pack(pady=5)
    power_indicator=ttk.Label(root,name="power_indicator",text="Battery rule: not evaluated")
    power_indicator.pack(pady=5)
    incoming = queue.Queue(maxsize=2)
    def read():
        try:
            while True:
                line = sys.stdin.buffer.readline(131073)
                if not line or len(line)>131072:
                    break
                incoming.put(json.loads(line.decode("utf-8")))
        except (OSError, ValueError, UnicodeError):
            pass
        finally:
            incoming.put(None)
    def send(value):
        sys.stdout.buffer.write((json.dumps(value,ensure_ascii=True)+"\n").encode("ascii"))
        sys.stdout.buffer.flush()
    def inspect():
        root.update_idletasks()
        widgets = []
        for child,role in ((header,"heading"),(editor,"editable_text"),(button,"button"),(status,"status")):
            widgets.append({"id":str(child),"role":role,"visible":bool(child.winfo_viewable()),
                            "enabled":str(child.cget("state"))!="disabled" if child in (editor,button) else True})
        return {"title":root.title(),"window_id":root.winfo_id(),"visible":bool(root.winfo_viewable()),
                "text":text(),"word_count":len(text().split()),"displayed_status":str(status.cget("text")),
                "widgets":widgets,"power_indicator":str(power_indicator.cget("text")),
                "power_indicator_visible":bool(power_indicator.winfo_viewable()),"scope":"owned notes window only"}
    def operate(cmd):
        action=cmd.get("action")
        if action=="observe":
            return inspect()
        if action in ("set","append"):
            value=cmd.get("text")
            if not isinstance(value,str) or len(value)>MAX_TEXT or len((text() if action=="append" else "")+value)>MAX_TEXT:
                raise ValueError("Notes limit exceeded")
            if action=="set":
                editor.delete("1.0","end")
            editor.insert("end-1c",value)
        elif action=="count":
            button.invoke()
        elif action=="power_indicator":
            if cmd.get("text") not in {"attention","normal"}:raise ValueError("Invalid indicator")
            power_indicator.configure(text="Battery rule: "+cmd["text"])
        elif action!="close":
            raise ValueError("Unknown action")
        return inspect()
    def poll():
        try:
            cmd=incoming.get_nowait()
        except queue.Empty:
            root.after(30,poll)
            return
        if cmd is None:
            root.destroy()
            return
        try:
            result=operate(cmd)
            send({"id":cmd["id"],"success":True,"view":result})
        except (ValueError,KeyError,tk.TclError):
            send({"id":cmd.get("id"),"success":False,"message":"Companion operation rejected"})
        if cmd.get("action")=="close":
            root.destroy()
        else:
            root.after(10,poll)
    threading.Thread(target=read,daemon=True).start()
    root.update()
    send({"id":"ready","success":True,"pid":os.getpid(),"view":inspect()})
    root.after(30,poll)
    root.mainloop()

if __name__=="__main__":
    main()
