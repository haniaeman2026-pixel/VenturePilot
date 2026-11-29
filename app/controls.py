import threading

_controls = {}

def register(session_id):
    pause = threading.Event()
    pause.set()
    cancel = threading.Event()
    _controls[session_id] = {"pause": pause, "cancel": cancel}
    return _controls[session_id]

def get(session_id):
    return _controls.get(session_id)

def request_pause(session_id):
    item = get(session_id)
    if item: item["pause"].clear()
    return bool(item)

def request_resume(session_id):
    item = get(session_id)
    if item: item["pause"].set()
    return bool(item)

def request_cancel(session_id):
    item = get(session_id)
    if item:
        item["cancel"].set()
        item["pause"].set()
    return bool(item)

def wait_if_paused(session_id):
    item = get(session_id)
    if not item: return False
    item["pause"].wait()
    return item["cancel"].is_set()

def cleanup(session_id):
    _controls.pop(session_id, None)
