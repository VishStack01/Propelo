"""Does a thread that kills its own process get to do anything afterwards?"""
import os, subprocess, sys, tempfile
CHILD = '''
import os, signal, sys, threading, time
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT)
def go():
    os.kill(os.getpid(), signal.SIGKILL)
    %s
    os.write(fd, b"still here")
if sys.argv[2] == "worker":
    threading.Thread(target=go).start()
    while True: time.sleep(.03)
go()
'''
def count(who, after, n=300):
    late = 0
    for i in range(n):
        f = os.path.join(tempfile.mkdtemp(), "x")
        subprocess.run([sys.executable, "-c", CHILD % after, f, who])
        late += os.path.exists(f) and os.path.getsize(f) > 0
    return late
if __name__ == "__main__":
    for who in ("main", "worker"):
        print(sys.platform, os.uname().machine, who, "went on after its own kill:", count(who, "pass"), "of 300; with a wait after the kill:", count(who, "time.sleep(60)"), "of 300", flush=True)
