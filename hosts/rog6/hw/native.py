import array,os,socket,sys
from pathlib import Path
def run(args):
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
        s.connect(str(Path(__file__).resolve().with_name('codec.sock')))
        data=b''.join(os.fsencode(x)+b'\0' for x in args)
        s.sendmsg([data],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array('i',[0,1,2]))])
        status=s.recv(1)
        return status[0] if status else 125
if __name__=='__main__':
    sys.exit(run(sys.argv[1:]))
