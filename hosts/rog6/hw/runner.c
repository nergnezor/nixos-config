#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/file.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <sys/stat.h>
#include <unistd.h>
#include <poll.h>

static void handle(int sock) {
    char buf[65536], control[CMSG_SPACE(sizeof(int)*3)];
    struct iovec vec = {buf,sizeof(buf)};
    struct msghdr msg = {.msg_iov=&vec,.msg_iovlen=1,.msg_control=control,.msg_controllen=sizeof(control)};
    alarm(10);
    ssize_t n=recvmsg(sock,&msg,MSG_CMSG_CLOEXEC);
    if(n<=0 || (msg.msg_flags&(MSG_TRUNC|MSG_CTRUNC)) || buf[n-1]!=0) _exit(1);
    struct cmsghdr *c=CMSG_FIRSTHDR(&msg);
    if(!c || c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_RIGHTS || c->cmsg_len!=CMSG_LEN(sizeof(int)*3)) _exit(1);
    int fds[3];
    memcpy(fds,CMSG_DATA(c),sizeof(fds));
    char *args[1026]={"./ffmpeg-android"};
    int count=1;
    for(char *p=buf;p<buf+n;p+=strlen(p)+1){
        if(count>1024) _exit(1);
        args[count++]=p;
    }
    alarm(0);
    pid_t parent=getpid(), pid=fork();
    if(pid<0) _exit(1);
    if(pid==0){
        prctl(PR_SET_PDEATHSIG,SIGKILL);
        if(getppid()!=parent) _exit(1);
        for(int i=0;i<3;i++) if(dup2(fds[i],i)<0) _exit(1);
        execv(args[0],args);
        _exit(127);
    }
    for(int i=0;i<3;i++) close(fds[i]);
    int status=0;
    struct pollfd client={sock,POLLIN,0};
    for(;;){
        pid_t rc=waitpid(pid,&status,WNOHANG);
        if(rc==pid) break;
        if(rc<0 && errno!=EINTR) _exit(1);
        if(poll(&client,1,100)>0){
            kill(pid,SIGKILL);
            waitpid(pid,NULL,0);
            _exit(1);
        }
    }
    unsigned char result=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
    send(sock,&result,1,MSG_NOSIGNAL);
    _exit(0);
}
int main(void){
    umask(0077);
    int lock=open("runner.lock",O_CREAT|O_RDWR|O_CLOEXEC,0600);
    if(lock<0 || flock(lock,LOCK_NB|LOCK_EX)<0) return 1;
    struct sockaddr_un addr={.sun_family=AF_UNIX,.sun_path="codec.sock"};
    int server=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    unlink(addr.sun_path);
    if(bind(server,(struct sockaddr*)&addr,sizeof(addr)) || listen(server,6)){perror("bind");return 2;}
    signal(SIGCHLD,SIG_IGN);
    for(;;){
        int fd=accept4(server,NULL,NULL,SOCK_CLOEXEC);
        if(fd<0){if(errno==EINTR) continue;return 3;}
        struct ucred peer;
        socklen_t len=sizeof(peer);
        if(!getsockopt(fd,SOL_SOCKET,SO_PEERCRED,&peer,&len) && peer.uid==getuid() && fork()==0){
            close(server);
            close(lock);
            signal(SIGCHLD,SIG_DFL);
            handle(fd);
        }
        close(fd);
    }
}
