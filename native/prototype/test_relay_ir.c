/* Read-only IR path against synthetic evdev: a short IR Home is reported as IRHOME, a held one
 * stays with webOS, Home control Off suppresses it, IR is never grabbed or re-emitted, losing the
 * IR source keeps the relay running, and a triple IR Home releases (exit 27). */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <time.h>
#include <errno.h>
#include <string.h>
#include <stdarg.h>
#include <assert.h>
#ifdef NDEBUG
#error "Relay QA requires active assertions"
#endif
#ifndef _IOC_READ
#define _IOC_READ IOC_OUT
#endif
static int fake_open(const char*,int,...),fake_close(int),fake_ioctl(int,unsigned long,...),fake_poll(struct pollfd*,nfds_t,int),fake_clock(clockid_t,struct timespec*),fake_flock(int,int);
static ssize_t fake_read(int,void*,size_t),fake_write(int,const void*,size_t);
#define open fake_open
#define close fake_close
#define ioctl fake_ioctl
#define poll fake_poll
#define clock_gettime fake_clock
#define flock fake_flock
#define read fake_read
#define write fake_write
/* A replay must never inspect or publish the installed Helper generation. */
#define CYTV_GENERATION_DIRECTORY "/dev/null/cytv-simulation"
#define main relay_main
#include "relay.c"
#undef main
static uint64_t now;static int grabbed,ir_grabbed,step,irhome,lost,hangup,polls;static char pending;
static int waiting_ir,returned_ir,magic_batch;
static int home_held,forwarded[8],forward_count;
static int panel_reports;
static int replay, blocked_write, emitted, forwarded_keys;
static struct ev keys[16];
static size_t passed;
static const struct ev *batch;
static size_t batch_size;
/* One step per 100 ms poll. Code -1 = idle, 'D'/'E' = controller command on stdin.
 * Held Home (1.2 s, autorepeat): nothing. Short Home: IRHOME. Off: short Home ignored. On again.
 * 2.5 s idle so earlier taps do not count, then a quick triple Home: two IRHOME, then exit 27. */
static const int baseline[][2]={{773,1},{773,2},{773,2},{773,2},{773,2},{773,2},{773,2},{773,2},{773,2},{773,2},{773,2},{773,2},{773,0},
 {773,1},{773,0},
 {'D',0},{773,1},{773,0},{'E',0},
 {-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},{-1,0},
 {773,1},{773,0},{773,1},{773,0},{773,1},{773,0}};
#define LENGTH(a) ((int)(sizeof(a)/sizeof((a)[0])))
/* -2 = SYN_DROPPED, -3 = SYN_REPORT. No device interaction in these fixtures. */
static const int off_on[][2]={{773,1},{'D',0},{'E',0},{773,0}};
static const int overflow_taps[][2]={{773,1},{773,0},{773,1},{773,0},{-2,0},
 {773,1},{773,0},{-3,0},{773,1},{773,0}};
static const int overflow_press[][2]={{773,1},{-2,0},{773,0},{-3,0},{773,0},{773,1},{773,0}};
static const int overflow_emergency[][2]={{773,1},{773,0},{773,1},{773,0},{-2,0},{-3,0},
 {773,1},{773,0},{773,1},{773,0},{773,1},{773,0}};
static const int (*script)[2]=baseline;
static int steps=LENGTH(baseline);
/* event0 = M-RCU [0] (fd 10), event1 = M-RCU [1] (fd 11), event5 = LGE RCU (fd 12). */
static int fake_open(const char*p,int flags,...){(void)flags;if(strstr(p,"relay.lock"))return 3;if(strstr(p,"/blocked")||strstr(p,"/watchdog"))return 4;if(!strcmp(p,"/dev/input/event0"))return 10;if(!strcmp(p,"/dev/input/event1"))return 11;if(!strcmp(p,"/dev/input/event5")&&!waiting_ir&&hangup!=3)return 12;
 if(!strcmp(p,"/dev/input/event9")&&(waiting_ir||hangup==3)&&now>=2300){assert((flags&O_ACCMODE)==O_RDONLY);return 13;}errno=ENOENT;return -1;}
static int fake_close(int fd){(void)fd;return 0;}
static int fake_flock(int fd,int flags){(void)fd;(void)flags;return 0;}
static int fake_clock(clockid_t id,struct timespec*t){t->tv_sec=now/1000+(id==CLOCK_REALTIME?1700000000:0);t->tv_nsec=(now%1000)*1000000;return 0;}
static int fake_ioctl(int fd,unsigned long request,...){
 va_list a;va_start(a,request);
 if(request==GRAB){int on=va_arg(a,int);va_end(a);if(fd==12||fd==13)ir_grabbed=1;if(fd==10)grabbed=on;return 0;}
 void*b=va_arg(a,void*);va_end(a);
 if(request==NAME(256)){strcpy(b,fd==10?"LGE M-RCU - Builtin [0]":fd==11?"LGE M-RCU - Builtin [1]":"LGE RCU");return 0;}
 memset(b,0,request==_IOR('E',0x40,int[6])||request==_IOR('E',0x41,int[6])?sizeof(int)*6:256);
 if(fd==11&&request==KEYSTATE(256)&&home_held)((unsigned char*)b)[773/8]|=1<<(773%8);
 return 0;
}
/* Each poll: heartbeat (or scripted command) on stdin plus the next scripted IR event. */
static int fake_poll(struct pollfd*p,nfds_t n,int timeout){(void)timeout;if(n==1){now+=50;p->revents=POLLIN;pending='P';return 1;}/* startup heartbeat */
 assert(n==4);now+=100;polls++;p[0].revents=0;p[1].revents=POLLIN;p[2].revents=0;p[3].revents=0;pending='P';
 if(hangup){
  assert(polls<40);
  if(polls==1&&hangup!=3){assert(p[2].fd==12);waiting_ir=1;
   p[2].revents=hangup==1?POLLHUP:POLLIN;
  }else if(p[2].fd==13){
   returned_ir++;p[2].revents=POLLIN;
   if(returned_ir>3)stop=1;
  }else assert(p[2].fd==-1);
  return 1;
 }
 assert(p[2].fd==12);if(step>=steps){stop=1;return 1;}if(!grabbed)return 1;
 if(script[step][0]==-1){step++;return 1;}
 if(script[step][0]=='D'||script[step][0]=='E'){pending=(char)script[step][0];step++;return 1;}
 p[magic_batch?0:2].revents=POLLIN;return 1;}
static ssize_t fake_read(int fd,void*b,size_t size){(void)size;if(fd==0){*(char*)b=pending;return 1;}
 if(hangup==2&&fd==12&&waiting_ir){errno=ENODEV;return -1;}
 if(fd==13&&returned_ir<=3){
  /* Orphaned key-up first, then one fresh press and release. */
  struct ev ev={0,0,1,773,returned_ir==2};memcpy(b,&ev,sizeof ev);return sizeof ev;
 }
 if(fd==(magic_batch?10:12)&&grabbed&&batch&&step<steps){
  assert(size>=batch_size);memcpy(b,batch,batch_size);step=steps;return batch_size;
 }
 if(fd==(magic_batch?10:12)&&grabbed&&step<steps){struct ev e={0,0,script[step][0]<0?0:1,(uint16_t)(script[step][0]==-2?3:script[step][0]==-3?0:script[step][0]),script[step][1]};step++;memcpy(b,&e,sizeof e);return sizeof e;}errno=EAGAIN;return -1;}
static ssize_t fake_write(int fd,const void*b,size_t size){
 if(replay){
  if(fd==1){
   if(fwrite(b,1,size,stdout)!=size)abort();
   if(size==5&&!memcmp(b,"HOME\n",5))emitted++;
  }
  if(fd==4&&size==7&&!memcmp(b,"stopped",7))blocked_write++;
  if(fd==11){
   const struct ev *events=b;
   for(size_t i=0;i<size/sizeof *events;i++)if(events[i].type==1){
    assert(forwarded_keys<LENGTH(keys));
    keys[forwarded_keys++]=events[i];
   }
  }
 }
 if(fd==1&&size>=6&&!memcmp(b,"PANEL ",6)){
  assert(magic_batch&&batch);
  assert(size==11&&!memcmp(b,"PANEL 5100\n",11));
  assert(passed==1 || passed==4 || passed==6 || passed==8 || passed==10);
  panel_reports++;
 }
 if(fd==1){if(size==7&&!memcmp(b,"IRHOME\n",7))irhome++;if(size==8&&!memcmp(b,"IR_LOST\n",8))lost++;}
 if(fd==11){
  if(magic_batch&&batch&&batch[0].code==139){
   assert(passed<batch_size/sizeof *batch&&size==sizeof *batch);
   assert(!memcmp(b,&batch[passed],size));
   passed++;
  }
  const struct ev*e=b;
  for(size_t i=0;i<size/sizeof*e;i++)if(e[i].code==773){
   assert(magic_batch&&forward_count<LENGTH(forwarded));
   forwarded[forward_count++]=e[i].value;
   home_held=e[i].value!=0;
  }
 }
 return (ssize_t)size;}
/* Simulate several already queued events being delivered by a single read. */
static void queued(const struct ev *events,size_t size,int expected,int reason){
 char *args[]={"relay",NULL};
 stop=grabbed=polls=waiting_ir=returned_ir=lost=irhome=hangup=step=0;
 now=5300;batch=events;batch_size=size;
 assert(relay_main(1,args)==reason);
 assert(!ir_grabbed&&irhome==expected);
 batch=NULL;
}
#define HOME_AT(t,v) {(t)/1000,((t)%1000)*1000,1,773,v}
static void queued_cases(void){
 const struct ev hold[]={HOME_AT(4000,1),HOME_AT(4600,2),HOME_AT(5200,0)};
 const struct ev taps[]={HOME_AT(4000,1),HOME_AT(4100,0),HOME_AT(4350,1),
                         HOME_AT(4450,0),HOME_AT(4700,1),HOME_AT(4800,0)};
 const struct ev wall[]={{1700000004,900000,1,773,1},{1700000005,0,1,773,0}};
 const struct ev invalid[]={
  HOME_AT(100,1),HOME_AT(200,0), /* stale */
  HOME_AT(4200,1),HOME_AT(4100,0), /* backwards */
  HOME_AT(4300,1),{4,1000000,1,773,0}, /* invalid microseconds */
  HOME_AT(4400,1),HOME_AT(0,0), /* missing clock mid-press */
  HOME_AT(8000,1),HOME_AT(8100,0), /* future */
  HOME_AT(4800,1),HOME_AT(4900,0) /* fresh tap after invalid input */
 };
 const struct ev unstamped[]={HOME_AT(0,1),HOME_AT(0,0)};
 queued(unstamped,sizeof unstamped,0,0); /* no evidence of duration */
 queued(hold,sizeof hold,0,0);
 queued(taps,sizeof taps,2,27);
 magic_batch=1;
 queued(taps,sizeof taps,0,27);
 queued(hold,sizeof hold,0,0);
 assert(forward_count==0);
 /* WebOS 26 panel buttons. Forward every event, including autorepeat and
  * key-up. Only a fresh Magic down can notify the active popup. */
 const struct ev panels[]={
   {5,100000,1,139,1},{5,200000,1,139,2},{5,300000,1,139,0},
   {1700000005,100000,1,793,1},{1700000005,200000,1,793,0},
   {5,100000,1,241,1},{5,200000,1,241,0},
   {5,100000,1,936,1},{5,200000,1,936,0},
   {5,100000,1,1023,1},{5,200000,1,1023,2},{5,300000,1,1023,0},
   {5,100000,1,115,1},{5,200000,1,115,0},
   {1,100000,1,139,1},{1,200000,1,139,0},
   {0,0,1,241,1},{0,0,1,241,0},
   {5,100000,3,139,1},{5,200000,0,0,0}
 };
 queued(panels,sizeof panels,0,0);
 assert(passed==LENGTH(panels)&&panel_reports==5);
 magic_batch=0;
 queued(panels,sizeof panels,0,0);
 assert(panel_reports==5);
 magic_batch=1;
 /* Switch both directions while Home is held. Stop while the third
  * forwarded press is still down, so cleanup must send the last up. */
 static const int modes[][2]={{'D',0},{773,1},{'E',0},{773,2},{773,0},
   {773,1},{'D',0},{773,2},{773,0},{773,1},{'E',0}};
 script=modes;steps=LENGTH(modes);
 stop=grabbed=polls=step=0;
 char *args[]={"relay",NULL};
 assert(relay_main(1,args)==0);
 assert(!home_held&&forward_count==5);
 assert(forwarded[0]==1&&forwarded[1]==2&&forwarded[2]==0);
 assert(forwarded[3]==1&&forwarded[4]==0);
 magic_batch=0;script=baseline;steps=LENGTH(baseline);
 queued(wall,sizeof wall,1,0);
 queued(invalid,sizeof invalid,1,0);
}
/* Closed, deterministic QA scenarios. Only fake_poll/read supply input.
 * Feed the real relay output to the controller fixture in a separate process. */
static int replay_magic(const char *scenario){
 static const int tap[][2]={{773,1},{773,0}};
 static const int hold[][2]={{773,1},{773,2},{773,2},{773,2},{773,2},{773,2},{773,0}};
 static const int triple[][2]={{773,1},{773,0},{773,1},{773,0},{773,1},{773,0}};
 static const int back[][2]={{412,1},{412,0}};
 static const int navigation[][2]={
  {103,1},{103,2},{103,0},{108,1},{108,0},{105,1},{105,0},{106,1},{106,0},
  {28,1},{28,0},{114,1},{114,0},{115,1},{115,0}};
 static const int interrupted[][2]={{773,1},{773,0},{773,1},{773,0},{115,1},{115,0},{773,1},{773,0}};
 int expected=1,reason=0;
 char *args[]={"relay","--home-off",NULL};
 int off=!strcmp(scenario,"off");
 if(off||!strcmp(scenario,"home")){
  script=tap;steps=LENGTH(tap);
  if(off)expected=0;
 }else if(!strcmp(scenario,"hold")){script=hold;steps=LENGTH(hold);}
 else if(!strcmp(scenario,"triple")){script=triple;steps=LENGTH(triple);expected=3;reason=27;}
 else if(!strcmp(scenario,"back")){script=back;steps=LENGTH(back);expected=0;}
 else if(!strcmp(scenario,"navigation")){script=navigation;steps=LENGTH(navigation);expected=0;}
 else if(!strcmp(scenario,"interrupted")){script=interrupted;steps=LENGTH(interrupted);expected=3;}
 else return 2;
 magic_batch=replay=1;
 int actual=relay_main(off?2:1,args);
 assert(actual==reason&&step==steps&&emitted==expected);
 assert(!grabbed&&!ir_grabbed&&!home_held&&!irhome&&blocked_write==1);
 /* Every non-Home event must survive unchanged and in order. */
 int sent=0;
 for(int i=0;i<steps;i++){
  if(script[i][0]==773&&!off)continue;
  assert(sent<forwarded_keys);
  assert(keys[sent].code==script[i][0]&&keys[sent].value==script[i][1]);
  sent++;
 }
 assert(sent==forwarded_keys);
 return 0;
}
int main(int argc,char**argv){
 if(argc==3&&!strcmp(argv[1],"replay"))return replay_magic(argv[2]);
 char*args[]={"relay",NULL};
 if(argc==2){
  int expected=0,reason=0;
  if(!strcmp(argv[1],"off-on")){script=off_on;steps=LENGTH(off_on);}
  else if(!strcmp(argv[1],"overflow-taps")){script=overflow_taps;steps=LENGTH(overflow_taps);expected=3;}
  else if(!strcmp(argv[1],"overflow-press")){script=overflow_press;steps=LENGTH(overflow_press);expected=1;}
  else if(!strcmp(argv[1],"overflow-emergency")){script=overflow_emergency;steps=LENGTH(overflow_emergency);expected=4;reason=27;}
  else return 2;
  int actual=relay_main(1,args);
  printf("IR scenario %s: exit=%d IRHOME=%d\n",argv[1],actual,irhome);fflush(stdout);
  assert(actual==reason);assert(irhome==expected);assert(!ir_grabbed&&step==steps);
  return 0;
 }
 assert(relay_main(1,args)==27);
 assert(!ir_grabbed&&step==steps);
 assert(irhome==3);/* short Home once, then the first two taps of the triple; held and Off: none */
 for(hangup=1;hangup<=3;hangup++){
  stop=grabbed=polls=waiting_ir=returned_ir=lost=irhome=0;now=0;
  assert(relay_main(1,args)==0);
  assert(lost==(hangup==3?0:1)&&irhome==1&&!ir_grabbed);
 }
 queued_cases();
 printf("PASS: IR Home on short release only (held Home left to webOS, none while Off), never grabbed or re-emitted; lost IR keeps relay running; triple IR Home releases\n");
}
