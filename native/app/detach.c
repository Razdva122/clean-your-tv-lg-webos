#include <unistd.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include "lock.h"
#include <string.h>
int main(int argc,char**argv){
 int after_manual = argc == 3 && !strcmp(argv[2], "--after-manual");
 if (after_manual) {
   /* The foreground setup process owns the Helper bus name until it exits. */
   struct pollfd release = {STDIN_FILENO, POLLIN | POLLHUP, 0};
   char unexpected;
   if (poll(&release, 1, 5000) <= 0 || read(STDIN_FILENO, &unexpected, 1) != 0) return 1;
 }
 if(!after_manual && (argc<3||strcmp(argv[2],"--controller")!=0)){
  /* The manual window lives for the SAM launch. Controller mode still detaches below. */
  setenv("NODE_PATH","/usr/lib/nodejs:/usr/lib/node_modules",1);
  execl("/usr/bin/node","node","/media/developer/apps/usr/palm/applications/com.local.nativehome/helper-entry.js",argc>1?argv[1]:"{}",(char*)0);_exit(2);
 }
int lock=acquire_lock("/media/developer/apps/usr/palm/applications/com.local.nativehome/state/controller.lock");if(lock<0)return 0;pid_t p=fork();if(p<0)return 1;if(p>0)return 0;setsid();setenv("NODE_PATH","/usr/lib/nodejs:/usr/lib/node_modules",1);int fd=open("/media/developer/apps/usr/palm/applications/com.local.nativehome/state/bootstrap.log",O_WRONLY|O_APPEND|O_CREAT,0660);if(fd>=0)dprintf(fd,"BOOTSTRAP uid=%d pid=%d\n",getuid(),getpid());if(fd>=0){dup2(fd,0);dup2(fd,1);dup2(fd,2);if(fd>2)close(fd);}execl("/usr/bin/node","node","/media/developer/apps/usr/palm/applications/com.local.nativehome/native.js",argc>1?argv[1]:"{}",(char*)0);_exit(2);}
