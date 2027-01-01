/* Independent compositor input/lifecycle health guardian. No mount operations. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/statvfs.h>
#ifdef __linux__
#include <sys/vfs.h>
#else
#include <sys/mount.h>
#endif
#include <time.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/prctl.h>
#endif

#if defined(CYTV_KEYFILTER_FIXTURE) && defined(__APPLE__)
#include <libproc.h>
#include <sys/proc.h>
#endif

#include "bounded-json.h"

#ifdef CYTV_KEYFILTER_FIXTURE
#define STATE FIXTURE_ROOT "/state"
#define VOLATILE FIXTURE_ROOT "/volatile"
#define HOME FIXTURE_ROOT "/home"
#define COMPOSITOR FIXTURE_ROOT "/compositor"
#define LUNA FIXTURE_ROOT "/luna"
#define SYSTEMCTL FIXTURE_ROOT "/systemctl"
#define INITCTL FIXTURE_ROOT "/initctl"
#define BOOT FIXTURE_ROOT "/boot"
#define TRUST_UID getuid()
#else
#define STATE "/var/lib/clean-your-tv-root/c1-keyfilter"
#define VOLATILE "/tmp/clean-your-tv-root-keyfilter"
#define HOME "/usr/bin/com.webos.app.home"
#define COMPOSITOR "/usr/bin/surface-manager-starfish"
#define LUNA "/usr/bin/luna-send"
#define SYSTEMCTL "/bin/systemctl"
#define INITCTL "/sbin/initctl"
#define BOOT "/proc/sys/kernel/random/boot_id"
#define TRUST_UID 0
#endif
static volatile sig_atomic_t interrupted;
static void on_signal(int s) { interrupted = s; }
static long long now_ms(void) {
  struct timespec t;
  if (clock_gettime(CLOCK_MONOTONIC, &t))
    return -1;
  return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
static unsigned long long mtime_ns(struct stat *s) {
#ifdef __APPLE__
  return (unsigned long long)s->st_mtimespec.tv_sec * 1000000000ULL +
         s->st_mtimespec.tv_nsec;
#else
  return (unsigned long long)s->st_mtim.tv_sec * 1000000000ULL +
         s->st_mtim.tv_nsec;
#endif
}
static int secure(const char *path, int directory) {
  struct stat s;
  return !lstat(path, &s) && s.st_uid == TRUST_UID && !(s.st_mode & 022) &&
         (directory ? S_ISDIR(s.st_mode) : S_ISREG(s.st_mode));
}
static int trusted_parents(const char *path) {
  char p[PATH_MAX];
  if (strlen(path) >= sizeof(p) || path[0] != '/')
    return 0;
  strcpy(p, path);
  for (char *q = p + 1; *q; q++)
    if (*q == '/') {
      *q = 0;
      struct stat s;
      if (lstat(p, &s) || !S_ISDIR(s.st_mode) ||
          (s.st_uid != TRUST_UID && s.st_uid != 0) ||
          ((s.st_mode & 022) && !(s.st_mode & S_ISVTX)))
        return 0;
      *q = '/';
    }
  return 1;
}
static int readfile(const char *path, char *buf, size_t size, int private) {
  int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
  if (fd < 0)
    return -1;
  struct stat s;
  if (fstat(fd, &s) ||
      (private &&
       (!S_ISREG(s.st_mode) || s.st_uid != TRUST_UID || (s.st_mode & 0777) != 0600))) {
    close(fd);
    return -1;
  }
  size_t n = 0;
  for (;;) {
    ssize_t z = read(fd, buf + n, size - 1 - n);
    if (z < 0 && errno == EINTR)
      continue;
    if (z < 0) {
      close(fd);
      return -1;
    }
    if (!z)
      break;
    n += (size_t)z;
    if (n == size - 1) {
      char c;
      if (read(fd, &c, 1) != 0) {
        close(fd);
        return -1;
      }
      break;
    }
  }
  close(fd);
  if (memchr(buf, 0, n))
    return -1;
  buf[n] = 0;
  return (int)n;
}
static int save(const char *name, const char *data) {
  char path[PATH_MAX], tmp[PATH_MAX];
  snprintf(path, sizeof(path), STATE "/%s", name);
  snprintf(tmp, sizeof(tmp), STATE "/.%s.%ld", name, (long)getpid());
  int f = open(tmp, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
  if (f < 0)
    return 0;
  size_t n = strlen(data), off = 0;
  while (off < n) {
    ssize_t z = write(f, data + off, n - off);
    if (z < 0 && errno == EINTR)
      continue;
    if (z <= 0) {
      close(f);
      unlink(tmp);
      return 0;
    }
    off += (size_t)z;
  }
  int ok = fsync(f) == 0;
  close(f);
  if (ok)
    ok = rename(tmp, path) == 0;
  if (!ok)
    unlink(tmp);
  int d = open(STATE, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  if (d < 0)
    return 0;
  if (fsync(d))
    ok = 0;
  close(d);
  return ok;
}
static int erase(const char *name) {
  char path[PATH_MAX];
  snprintf(path, sizeof(path), STATE "/%s", name);
  if (unlink(path) && errno != ENOENT)
    return 0;
  int d = open(STATE, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  if (d < 0)
    return 0;
  int ok = !fsync(d);
  close(d);
  return ok;
}
static int digits(const char *s, size_t n) {
  if (!n || n > 20 || (n > 1 && *s == '0'))
    return 0;
  for (size_t i = 0; i < n; i++)
    if (s[i] < '0' || s[i] > '9')
      return 0;
  return 1;
}
static int hex32(const char *s) {
  if (strlen(s) != 32)
    return 0;
  for (int i = 0; i < 32; i++)
    if (!((s[i] >= '0' && s[i] <= '9') || (s[i] >= 'a' && s[i] <= 'f')))
      return 0;
  return 1;
}
static int uuid(const char *s) {
  if (strlen(s) != 36)
    return 0;
  for (int i = 0; i < 36; i++)
    if (i == 8 || i == 13 || i == 18 || i == 23) {
      if (s[i] != '-')
        return 0;
    } else if (!((s[i] >= '0' && s[i] <= '9') || (s[i] >= 'a' && s[i] <= 'f')))
      return 0;
  return 1;
}
struct config {
  char token[33], boot[37];
  unsigned long long dev, ino, size, mtime;
  int embedded;
};
static struct config cfg;
static int boot_matches;
static int uintline(char **p, const char *key, unsigned long long *v) {
  size_t n = strlen(key);
  if (strncmp(*p, key, n))
    return 0;
  char *start = *p + n, *end = strchr(start, '\n');
  if (!end || !digits(start, (size_t)(end - start)))
    return 0;
  errno = 0;
  char *tail;
  *v = strtoull(start, &tail, 10);
  if (errno || tail != end)
    return 0;
  *p = end + 1;
  return 1;
}
static int config_read(void) {
  char b[512], boot[64];
  int n = readfile(STATE "/config", b, sizeof(b), 1);
  if (n < 0)
    return 0;
  char *p = b;
  const char native_header[] = "CYTV-C1-KEYFILTER-1\ntoken ";
  const char embedded_header[] = "CYTV-QML-KEYFILTER-1\ntoken ";
  if (!strncmp(p, native_header, sizeof(native_header) - 1)) {
    cfg.embedded = 0;
    p += sizeof(native_header) - 1;
  } else if (!strncmp(p, embedded_header, sizeof(embedded_header) - 1)) {
    cfg.embedded = 1;
    p += sizeof(embedded_header) - 1;
  } else {
    return 0;
  }
  if (strlen(p) < 33 || p[32] != '\n')
    return 0;
  memcpy(cfg.token, p, 32);
  cfg.token[32] = 0;
  p += 33;
  if (!hex32(cfg.token) || strncmp(p, "boot ", 5) || strlen(p) < 42)
    return 0;
  p += 5;
  memcpy(cfg.boot, p, 36);
  cfg.boot[36] = 0;
  if (p[36] != '\n' || !uuid(cfg.boot))
    return 0;
  p += 37;
  if (!uintline(&p, "dev ", &cfg.dev) || !uintline(&p, "ino ", &cfg.ino) ||
      !uintline(&p, "size ", &cfg.size) ||
      !uintline(&p, "mtime_ns ", &cfg.mtime) || *p)
    return 0;
  if (readfile(BOOT, boot, sizeof(boot), 0) != 37 || boot[36] != '\n')
    return 0;
  boot[36] = 0;
  boot_matches = !strcmp(boot, cfg.boot);
  return 1;
}
/* Called while holding the operation lock. A delayed old process cannot mutate
 * a newer attempt after it dropped that lock for input, child work or
 * retirement. */
static int same_config(void) {
  struct config expected = cfg;
  int previous_boot = boot_matches;
  int valid = config_read();
  int same = valid && !strcmp(expected.token, cfg.token) &&
             !strcmp(expected.boot, cfg.boot) && expected.dev == cfg.dev &&
             expected.ino == cfg.ino && expected.size == cfg.size &&
             expected.mtime == cfg.mtime && expected.embedded == cfg.embedded;
  cfg = expected;
  boot_matches = previous_boot;
  return same;
}
static int stock_identity(void) {
  const char *target = cfg.embedded ? COMPOSITOR : HOME;
  if (!trusted_parents(target)) return 0;
  int fd = open(target, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  if (fd < 0) return 0;
  struct stat s;
  int ok = !fstat(fd, &s) && S_ISREG(s.st_mode) && s.st_nlink == 1 &&
           !(s.st_mode & 07022) && (s.st_mode & 0111) &&
           s.st_size >= 52 && s.st_size <= 16 * 1024 * 1024;
  if (ok && s.st_uid != TRUST_UID) {
    struct statfs fs;
    struct statvfs vfs;
    ok = !fstatfs(fd, &fs) && !fstatvfs(fd, &vfs) &&
         (vfs.f_flag & ST_RDONLY);
#ifdef __linux__
    ok = ok && fs.f_type == 0x73717368;
#else
    ok = ok && !strcmp(fs.f_fstypename, "squashfs");
#endif
  }
  ok = ok && (unsigned long long)s.st_dev == cfg.dev &&
       (unsigned long long)s.st_ino == cfg.ino &&
       (unsigned long long)s.st_size == cfg.size && mtime_ns(&s) == cfg.mtime;
  close(fd);
  return ok;
}
static unsigned long long parse_proc_start(const char *b) {
  const char *p = strrchr(b, ')');
  if (!p || p[1] != ' ' || !p[2] || p[3] != ' ' || p[2] == 'Z' || p[2] == 'X' ||
      p[2] == 'x')
    return 0;
  p += 2;
  for (int f = 3; f < 22; f++) {
    p = strchr(p, ' ');
    if (!p)
      return 0;
    p++;
  }
  const char *end = p;
  while (*end >= '0' && *end <= '9')
    end++;
  if (!digits(p, (size_t)(end - p)) || (*end && *end != ' ' && *end != '\n'))
    return 0;
  errno = 0;
  unsigned long long start = strtoull(p, NULL, 10);
  return errno ? 0 : start;
}
static unsigned long long process_start(long pid) {
#if defined(CYTV_KEYFILTER_FIXTURE) && defined(__APPLE__)
  /* Match the Linux fixture's PID/start validation without spawning ps
   * under the state lock on every heartbeat or polling timeout. */
  struct proc_bsdinfo info;
  if (pid<=0 || pid>INT_MAX ||
      proc_pidinfo((int)pid, PROC_PIDTBSDINFO, 0, &info, sizeof(info))!=sizeof(info) ||
      info.pbi_status==SZOMB || info.pbi_pid!=(uint32_t)pid) return 0;
  return info.pbi_start_tvsec*1000000ULL + info.pbi_start_tvusec;
#else
  char path[64], b[4096];
  snprintf(path, sizeof(path), "/proc/%ld/stat", pid);
  return readfile(path, b, sizeof(b), 0) < 0 ? 0 : parse_proc_start(b);
#endif
}
static int latch_read(char *reason) {
  char b[160], token[33], why[64];
  int used = 0, n = readfile(STATE "/stopped", b, sizeof(b), 1);
  if (n < 0) {
    struct stat suspect;
    return lstat(STATE "/stopped", &suspect) == 0 || errno != ENOENT ? -1 : 0;
  }
  if (sscanf(b, "%32[a-f0-9] %63[a-z_]\n%n", token, why, &used) != 2 ||
      used != n || !hex32(token))
    return -1;
  if (strcmp(token, cfg.token))
    return 0;
  strcpy(reason, why);
  return 1;
}
/* Diagnostic only. Never change the durable latch or retry a failed log write. */
static void record_boot_restore(void) {
  const char *boot=getenv("CYTV_BOOT_RESTORE");
  if (!boot || strcmp(boot,"1")) return;
  int fd=open(STATE "/native.log",O_WRONLY|O_APPEND|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
  if (fd<0) return;
  struct stat s;
  if (!fstat(fd,&s) && S_ISREG(s.st_mode) && s.st_uid==TRUST_UID &&
      s.st_nlink==1 && !(s.st_mode&077)) {
    char line[128];
    int n=snprintf(line,sizeof(line),"{\"event\":\"boot-restore-off\",\"token\":\"%s\"}\n",cfg.token);
    if (n>0 && (size_t)n<sizeof(line)) {
      ssize_t written=write(fd,line,(size_t)n);
      (void)written;
    }
  }
  close(fd);
}
static int stop(const char *reason) {
  if (!same_config())
    return 0;
  char old[64], b[160];
  int latched = latch_read(old);
  if (latched < 0)
    return 0;
  /* A later explicit Off can revoke a normal shutdown's restart authority.
   * An emergency or fault stop is sticky for the lifetime of this token. */
  if (latched > 0 && strcmp(old,"normal_shutdown"))
    reason = old;
  snprintf(b, sizeof(b), "%s %s\n", cfg.token, reason);
  if (!save("stopped", b) || !save("outcome", b)) return 0;
  if (!strcmp(reason,"explicit_off") && (!latched || !strcmp(old,"normal_shutdown")))
    record_boot_restore();
  return 1;
}
/* Persistent identity is written once. Heartbeats stay in private volatile files. */
static struct {
  char token[33], boot[37];
  long pid;
  unsigned long long start;
  long long born;
} active;
static int private_dir(const char *path) {
  struct stat s;
  return trusted_parents(path) && !lstat(path, &s) &&
         S_ISDIR(s.st_mode) && s.st_uid == TRUST_UID && !(s.st_mode & 077);
}
static int private_lock(const char *name,int milliseconds) {
  if (!private_dir(STATE) || !trusted_parents(STATE "/config")) return -1;
  char path[PATH_MAX];
  snprintf(path,sizeof(path),STATE "/%s",name);
  int fd = open(path, O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC, 0600);
  struct stat s;
  if (fd < 0) return -1;
  if (fstat(fd,&s) || !S_ISREG(s.st_mode) || s.st_uid != TRUST_UID ||
      (s.st_mode & 077)) { close(fd); return -1; }
  long long until = now_ms()+milliseconds;
  while (flock(fd,LOCK_EX|LOCK_NB)) {
    if ((errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) || now_ms()>=until) {
      close(fd); return -1;
    }
    poll(NULL,0,5);
  }
  return fd;
}
static int lock_wait(int milliseconds) { return private_lock("lock",milliseconds); }
static int lock_state(void) { return lock_wait(1000); }
static int effect_fd=-1;
static int absent(const char *path) {
  struct stat s;
  return lstat(path,&s) && errno == ENOENT;
}
static int active_read(void) {
  char b[256], expected[256];
  memset(&active,0,sizeof(active));
  int n = readfile(STATE "/active",b,sizeof(b),1);
  if (n < 0) return absent(STATE "/active") ? 0 : -1;
  if (sscanf(b,"CYTV-KEYFILTER-ACTIVE-1\n%32[a-f0-9]\n%36[a-f0-9-]\n%ld %llu %lld",
             active.token,active.boot,&active.pid,&active.start,&active.born) != 5 ||
      !hex32(active.token) || !uuid(active.boot) || active.pid <= 1 ||
      active.pid > INT_MAX || !active.start || active.born < 0) return -1;
  snprintf(expected,sizeof(expected),"CYTV-KEYFILTER-ACTIVE-1\n%s\n%s\n%ld %llu %lld\n",
           active.token,active.boot,active.pid,active.start,active.born);
  return !strcmp(b,expected) && !strcmp(active.token,cfg.token) &&
         !strcmp(active.boot,cfg.boot) ? 1 : -1;
}
static int active_live(void) {
  return boot_matches && active.pid > 1 && active.start &&
         process_start(active.pid) == active.start;
}
static int active_write(void) {
  char b[256];
  snprintf(b,sizeof(b),"CYTV-KEYFILTER-ACTIVE-1\n%s\n%s\n%ld %llu %lld\n",
           active.token,active.boot,active.pid,active.start,active.born);
  return save("active",b);
}
static int volatile_ready(void) {
  if (mkdir(VOLATILE,0700) && errno != EEXIST) return 0;
  return private_dir(VOLATILE);
}
static int pulse_write(const char *name, long long input, long long control, int armed) {
  if (!private_dir(VOLATILE)) return 0;
  char p[PATH_MAX], tmp[PATH_MAX], b[256];
  snprintf(p,sizeof(p),VOLATILE "/%s",name);
  snprintf(tmp,sizeof(tmp),VOLATILE "/.%s.%ld",name,(long)getpid());
  int n=snprintf(b,sizeof(b),"%s %ld %llu %lld %lld %d\n",active.token,active.pid,
                 active.start,input,control,armed);
  int fd=open(tmp,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
  if (fd<0) return 0;
  int ok=write(fd,b,(size_t)n)==n;
  close(fd);
  if (ok) ok=!rename(tmp,p);
  if (!ok) unlink(tmp);
  return ok;
}
static int pulse_read(const char *name, long long *input, long long *control, int *armed) {
  char p[PATH_MAX], b[256], expected[256], token[33];
  long pid; unsigned long long start;
  if (!private_dir(VOLATILE)) return 0;
  snprintf(p,sizeof(p),VOLATILE "/%s",name);
  if (readfile(p,b,sizeof(b),1)<0 ||
      sscanf(b,"%32[a-f0-9] %ld %llu %lld %lld %d",token,&pid,&start,input,control,armed)!=6 ||
      *input<0 || *control<0 || (*armed<0 || *armed>(!strcmp(name,"health") ? 4 : 1))) return 0;
  snprintf(expected,sizeof(expected),"%s %ld %llu %lld %lld %d\n",token,pid,start,*input,*control,*armed);
  return !strcmp(expected,b) && !strcmp(token,active.token) &&
         ((pid==active.pid && start==active.start) ||
          (!strcmp(name,"broker") && pid==0 && start==0));
}
static int fresh(long long stamp) {
  long long now=now_ms();
  return stamp>0 && now>=stamp && now-stamp<2000;
}
/* Health modes 2 and 3 support input reconnection; 4 waits for the
 * guardian's broker reattachment barrier. */
static int broker_recoverable(long long stamp, int mode) {
  long long now=now_ms();
  return !cfg.embedded && (mode==2 || mode==3 || mode==4) &&
         stamp>0 && now>=stamp && now-stamp<15000;
}
static int health(void) {
  long long i,c,b,u; int armed,unused;
  return active_live() && stock_identity() &&
         pulse_read("health",&i,&c,&armed) && (armed==1 || armed==3) && fresh(i) && fresh(c) &&
         pulse_read("broker",&b,&u,&unused) && fresh(b) && now_ms()>=u;
}
/* Mode 3 permits a recoverable input gap; mode 2 is the suspended route.
 * Only a bounded broker gap on a live attempt can be renewed. */
static int reconnecting(void) {
  long long i,c,b,u; int mode,unused;
  return active_live() && stock_identity() &&
         pulse_read("health",&i,&c,&mode) && (mode==2 || mode==3 || mode==4) &&
         fresh(c) && pulse_read("broker",&b,&u,&unused) &&
         (fresh(b) || broker_recoverable(b,mode)) &&
         (mode==2 || mode==4 || !fresh(i) || !fresh(b) || now_ms()<u);
}
/* A bounded valid startup is stock routing, but not retired-stock proof. */
static int pending(void) {
  long long i,c,b,u; int armed,unused;
  return active_live() && stock_identity() && now_ms()>=active.born &&
         now_ms()-active.born<2000 &&
         pulse_read("health",&i,&c,&armed) && !armed &&
         (!i || fresh(i)) && (!c || fresh(c)) &&
         ((pulse_read("broker",&b,&u,&unused) && fresh(b)) || absent(VOLATILE "/broker"));
}
static int reply_with_detail(int success, int valid, const char *reason,
                              const char *detail_key, const char *detail_value) {
  char why[64];
  int jr=valid ? active_read() : -1;
  int stopped=valid ? latch_read(why) : -1;
  valid=valid && jr>=0 && stopped>=0;
  int healthy=valid && jr>0 && !stopped && health();
  int stock=valid && stock_identity() && (jr==0 || !active_live());
  const char *state=!valid ? "blocked" : healthy ? "armed" : stopped ? "stopped" : (jr>0 && reconnecting()) ? "reconnecting" : (stock || (jr>0 && pending())) ? "stock" : "blocked";
  if (stopped>0 && !strcmp(reason,"none")) reason=why;
  printf("{\"returnValue\":%s,\"backend\":\"c1-native-gate\",\"routing\":\"compositor-keyfilter-v1\","
         "\"state\":\"%s\",\"mounted\":false,\"healthy\":%s,\"stock_verified\":%s,"
         "\"stopped\":%s,\"token\":\"%s\",\"guardian_pid\":%ld,\"reason\":\"%s\",\"profiles\":null%s%s%s%s%s}\n",
         success&&valid ? "true":"false",state,healthy ? "true":"false",stock ? "true":"false",
         stopped!=0 ? "true":"false",cfg.token,jr>0 ? active.pid:0,reason,
         detail_value ? ",\"":"", detail_value ? detail_key:"", detail_value ? "\":\"":"", detail_value ? detail_value:"", detail_value ? "\"":"");
  return success&&valid ? 0:1;
}
static int reply(int success, int valid, const char *reason) {
  return reply_with_detail(success, valid, reason, NULL, NULL);
}
static int channel_fd(int fd, int output) {
  struct stat s; int flags=fcntl(fd,F_GETFL);
  return fd>2 && flags>=0 && !fstat(fd,&s) && S_ISFIFO(s.st_mode) &&
         (output ? (flags&O_ACCMODE)!=O_RDONLY : (flags&O_ACCMODE)==O_RDONLY);
}
static int separate_pipes(int a,int b) {
  struct stat x,y;
  return !fstat(a,&x) && !fstat(b,&y) && (x.st_dev!=y.st_dev || x.st_ino!=y.st_ino);
}
struct channel { char line[32]; size_t len; long long last, checked, waiting; int ready; int recheck, wait_input, boot_wait; };
static const char *consume(int fd,struct channel *c,int controller) {
  char ch;
  ssize_t n=read(fd,&ch,1);
  if (n<0 && (errno==EINTR || errno==EAGAIN)) return NULL;
  if (n<=0) return controller ? "controller_lost":"input_lost";
  if (ch=='\n') {
    c->line[c->len]=0; c->len=0;
    if ((!c->ready && !strcmp(c->line,"READY")) || (c->ready && !strcmp(c->line,"PING"))) {
      if (!c->waiting && (!c->ready || !c->recheck || fresh(c->last))) c->last=now_ms();
      c->ready=1; return NULL;
    }
    int wait_frame=c->wait_input && !strncmp(c->line,"WAIT ",5);
    if (c->recheck && ((wait_frame && (c->ready || c->boot_wait)) ||
                       (c->ready && !strncmp(c->line,"CHECK ",6)))) {
      char *stamp=c->line+(wait_frame ? 5 : 6);
      errno=0;
      if (!digits(stamp,strlen(stamp))) return "malformed_input";
      long long checked=strtoll(stamp,NULL,10), now=now_ms();
      if (errno || checked>now) return "malformed_input";
      if (checked<=0) return "malformed_input";
      if (wait_frame) {
        /* A completed scan keeps the reader alive but cannot authorize Home. */
        if (checked>=c->waiting && now-checked<2000) {
          c->ready=1;
          c->waiting=checked;
          c->checked=0;
        }
      } else if (checked>c->last && now-checked<350 &&
                 (c->waiting ? (fresh(c->waiting) && checked>=c->waiting) : now-c->last<62000)) {
        c->checked=checked;
      }
      return NULL;
    }
    if (!strcmp(c->line,"ESCAPE")) return "escape";
    if (!strcmp(c->line,"LGHOME")) return "lg_home";
    if (!strcmp(c->line,"LOST")) return controller ? "controller_lost":"input_lost";
    return "malformed_input";
  }
  if (c->len>=sizeof(c->line)-1 ||
      ((ch<'A' || ch>'Z') && !(c->recheck && (ch==' ' || (ch>='0' && ch<='9')))))
    return "malformed_input";
  c->line[c->len++]=ch;
  return NULL;
}
/* Consume at most one frame per channel before rechecking both deadlines.
 * A partial write must never make this sole pipe reader wait for another byte. */
static const char *consume_frame(int fd, struct channel *c, int controller) {
  struct pollfd next={fd,POLLIN,0};
  for (size_t i=0;i<sizeof(c->line);i++) {
    const char *reason=consume(fd,c,controller);
    if (reason || !c->len) return reason;
    if (poll(&next,1,0)!=1 || !(next.revents&POLLIN)) break;
  }
  return NULL;
}
static const char *input_timeout_phase(const struct channel *c) {
  if (c->waiting) return "waiting-for-input-rescan";
  return c->ready ? "waiting-for-ping":"waiting-for-ready";
}
static int input_expired(const struct channel *c, long long born, int armed, long long now) {
  if (c->waiting) return now-c->waiting>=2000;
  /* Legacy readers can revalidate a short silent gap within their original deadline. */
  return now-(c->ready ? c->last : born)>=(armed && c->recheck ? 62000 : 2000);
}
/* Child has a new process group, fixed argv/env, capped output and deadline. */
static int child_output(char *const args[], char *b, size_t limit, int *exit_status,
                        int timeout, int honor_interrupt, const char **failure) {
  int out[2], in[2];
  if (!secure(args[0], 0) || !trusted_parents(args[0]) || access(args[0], X_OK))
    return 0;
  if (pipe(out))
    return 0;
  if (pipe(in)) {
    close(out[0]);
    close(out[1]);
    return 0;
  }
  pid_t owner=getpid();
  pid_t pid = fork();
  if (pid < 0) {
    close(out[0]);
    close(out[1]);
    close(in[0]);
    close(in[1]);
    return 0;
  }
  if (!pid) {
#ifdef __linux__
    if (prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=owner) _exit(127);
#else
    (void)owner;
#endif
    setpgid(0, 0);
    dup2(in[0], 0);
    dup2(out[1], 1);
    dup2(out[1], 2);
    struct rlimit r;
    unsigned long max = 65536;
    if (!getrlimit(RLIMIT_NOFILE, &r) && r.rlim_cur < max)
      max = (unsigned long)r.rlim_cur;
    /* Retain the effect lock through exec: even abrupt parent death cannot
     * let a successful restore overtake this still-running fixed LS2 child. */
    if (effect_fd>=0) fcntl(effect_fd,F_SETFD,0);
    for (unsigned long f = 3; f < max; f++)
      if ((int)f!=effect_fd) close((int)f);
    char *env[] = {"PATH=/usr/bin:/bin", "LANG=C", NULL};
#if defined(CYTV_KEYFILTER_FIXTURE) && defined(__APPLE__)
    /* The three fixture commands are generated /bin/sh scripts. On macOS
     * the first exec of each temporary script can exceed the 500 ms probe
     * budget on its own. Use their interpreter without changing deadlines. */
    char *script[9] = {"/bin/sh"};
    int i=0;
    for (; args[i] && i<7; i++) script[i+1]=args[i];
    if (!args[i]) execve(script[0], script, env);
#else
    execve(args[0], args, env);
#endif
    _exit(127);
  }
  setpgid(pid, pid);
  close(out[1]);
  close(in[0]);
  fcntl(out[0], F_SETFL, O_NONBLOCK);
  size_t n = 0;
  long long deadline = now_ms() + timeout;
  int status = 0, done = 0, ok = 1;
  for (;;) {
    if (!done) {
      if (now_ms() >= deadline || (honor_interrupt && interrupted)) {
        if (failure) *failure = interrupted ? "interrupted" : "launch-timeout";
        ok = 0;
        break;
      }
      struct pollfd p = {out[0], POLLIN | POLLHUP, 0};
      if (poll(&p, 1, 25) < 0 && errno != EINTR) {
        ok = 0;
        break;
      }
    }
    /* One final drain after waitpid sees the exit closes the read/exit race. */
    for (;;) {
      ssize_t r = read(out[0], b + n, limit - n);
      if (r > 0) {
        n += (size_t)r;
        if (n >= limit) {
          if (failure) *failure = "launch-invalid-reply";
          ok = 0;
          break;
        }
      } else if (r < 0 && errno == EINTR)
        continue;
      else
        break;
    }
    if (done || !ok)
      break;
    pid_t w = waitpid(pid, &status, WNOHANG);
    if (w == pid)
      done = 1;
    else if (w < 0 && errno != EINTR) {
      ok = 0;
      break;
    }
  }
  kill(-pid, SIGKILL);
  if (!done) {
    long long reap_deadline = now_ms() + 250;
    while (now_ms() < reap_deadline) {
      pid_t reaped = waitpid(pid, &status, WNOHANG);
      if (reaped == pid) {
        done = 1;
        break;
      }
      if (reaped < 0 && errno != EINTR)
        break;
      poll(NULL, 0, 5);
    }
    if (!done)
      ok = 0;
  }
  close(in[1]);
  close(out[0]);
  if (!ok || !WIFEXITED(status))
    return 0;
  if (memchr(b, 0, n)) {
    if (failure) *failure = "launch-invalid-reply";
    return 0;
  }
  b[n] = 0;
  *exit_status = WEXITSTATUS(status);
  return 1;
}
/* Only the factory shutdown/reboot scripts establish Upstart shutdown intent.
 * RUNLEVEL belongs to the event/job environment, not a proven global variable.
 * Unknown state, a missing job or an unavailable daemon is never authorization. */
static int upstart_shutdown_job(const char *job) {
  char output[128], expected[64];
  int status;
  char *args[] = {INITCTL, "status", (char *)job, NULL};
  if (!child_output(args,output,sizeof(output)-1,&status,500,0,NULL) || status)
    return -1;
  snprintf(expected,sizeof(expected),"%s stop/waiting\n",job);
  if (!strcmp(output,expected)) return 0;
  snprintf(expected,sizeof(expected),"%s start/running, process ",job);
  size_t prefix=strlen(expected), n=strlen(output);
  if (strncmp(output,expected,prefix) || n<=prefix+1 || output[n-1]!='\n' ||
      !digits(output+prefix,n-prefix-1)) return -1;
  errno=0;
  unsigned long long pid=strtoull(output+prefix,NULL,10);
  return !errno && pid>1 && pid<=INT_MAX ? 1:-1;
}
static int normal_shutdown(void) {
  char output[64];
  int status;
  struct stat s;
  /* A present systemd observer owns the decision, even when it fails. Never
   * turn its timeout/error into permission through another init adapter. */
  if (!lstat(SYSTEMCTL,&s)) {
    char *args[] = {SYSTEMCTL, "is-system-running", NULL};
    return child_output(args,output,sizeof(output)-1,&status,500,0,NULL) &&
           status==1 && !strcmp(output,"stopping\n");
  }
  if (errno!=ENOENT || !trusted_parents(INITCTL) || !secure(INITCTL,0) ||
      access(INITCTL,X_OK)) return 0;
  int shutdown=upstart_shutdown_job("shutdown");
  return shutdown==1 || (shutdown==0 && upstart_shutdown_job("reboot")==1);
}
/* Do not retain raw LS2 text. A no-instance reply cannot
 * rule out a previously accepted launch that has not acquired a process. */
struct close_detail { char result[32]; };
static int luna_timeout(const char *method, const char *app, const char **failure,
                struct close_detail *detail, int timeout) {
  char payload[160], b[CYTV_JSON_LIMIT + 1];
  int status;
  snprintf(payload, sizeof(payload), "{\"id\":\"%s\"}", app);
  char *args[] = {LUNA, "-n", "1", (char *)method, payload, NULL};
  if (detail) strcpy(detail->result,"command-failed");
  if (failure) *failure = "launch-command-failed";
  if (!child_output(args,b,CYTV_JSON_LIMIT,&status,timeout,1,failure) || status)
    return 0;
  struct json j;
  if (detail) strcpy(detail->result,"invalid-reply");
  if (failure) *failure = "launch-invalid-reply";
  if (!parse(&j,b)) return 0;
  if (literal(&j,field(&j,0,"returnValue"),"true")) return 1;
  if (failure && literal(&j,field(&j,0,"returnValue"),"false"))
    *failure = "launch-rejected";
  /* Only this owned close is idempotent, and only when SAM reports that this
   * exact app already has no running instance. */
  if (strcmp(method,"luna://com.webos.applicationManager/closeByAppId") ||
      strcmp(app,"com.cleanyourtv.root.preview") ||
      !literal(&j,field(&j,0,"returnValue"),"false"))
    return 0;
  if (detail) {
    strcpy(detail->result,"rejected");
    int id=field(&j,0,"errorCode");
    if (cfg.embedded && id<0 && j.t[0].children==2) {
      int text=field(&j,0,"errorText");
      if (literal(&j,text,"\"app is not running\""))
        strcpy(detail->result,"legacy-not-running-no-code");
      else if (literal(&j,text,"\"no app description\""))
        strcpy(detail->result,"legacy-no-app-description");
    }
    if (id>=0) {
      const char *start=j.s+j.t[id].start;
      size_t len=(size_t)(j.t[id].end-j.t[id].start);
      size_t sign=(*start=='-');
      if (len>sign && len-sign<=4 && digits(start+sign,len-sign))
        snprintf(detail->result,sizeof(detail->result),"rejected-%.*s",(int)len,start);
    }
  }
  /* SAM PolicyManager::close uses ErrCode_CLOSE (40) and names the app. */
  if (literal(&j,field(&j,0,"errorCode"),"40") &&
      literal(&j,field(&j,0,"errorText"),
              "\"com.cleanyourtv.root.preview is not running\""))
    return 1;
  /* Stock SAM on webOS 6.5.3 (OLED55C14LB 03.53.45) answers errorCode 1 with
   * this fixed text. It reuses errorCode 1 for other failures, such as "no
   * valid life handler" for an unknown id, so the text must match as well. */
  return literal(&j,field(&j,0,"errorCode"),"1") &&
         literal(&j,field(&j,0,"errorText"),"\"app is not running\"");
}
static int luna(const char *method, const char *app, const char **failure,
                struct close_detail *detail) {
  return luna_timeout(method,app,failure,detail,2000);
}

#define SPLIT_OVERLAY "click.cytv.root.overlay"
#ifdef CYTV_KEYFILTER_FIXTURE
#define SPLIT_APPS FIXTURE_ROOT "/apps/"
#define SPLIT_PREF FIXTURE_ROOT "/split-route.json"
#else
#define SPLIT_APPS "/media/developer/apps/usr/palm/applications/"
#define SPLIT_PREF "/var/lib/clean-your-tv-root/split-route.json"
#endif

/* Only the fixed, verified companion can replace CARD for a short Home.
 * Match intent_runtime.split_stamp without starting Python on the key path. */
static int split_overlay(void) {
#ifndef CYTV_KEYFILTER_FIXTURE
  if (strcmp("com.cleanyourtv.root.preview","click.cytv.root.home")) return 0;
#endif
  const char *files[]={SPLIT_APPS "click.cytv.root.home/appinfo.json",
                       SPLIT_APPS SPLIT_OVERLAY "/appinfo.json",
                       SPLIT_APPS SPLIT_OVERLAY "/index.html",
                       SPLIT_APPS SPLIT_OVERLAY "/split-overlay.js"};
  struct stat s;
  char actual[512], expected[512]="{\"ribbon\":true,\"stamp\":\"";
  if (lstat(SPLIT_PREF,&s) || !S_ISREG(s.st_mode) || s.st_nlink!=1) return 0;
  int n=readfile(SPLIT_PREF,actual,sizeof(actual),1);
  size_t used=strlen(expected);
  if (n<0 || (size_t)n<=used || memcmp(actual,expected,used)) return 0;
  for (size_t i=0;i<sizeof(files)/sizeof(*files);i++) {
    if (lstat(files[i],&s) || !S_ISREG(s.st_mode) || s.st_uid!=TRUST_UID ||
        s.st_nlink!=1 || (s.st_mode&07000)) return 0;
#ifdef __APPLE__
    const struct timespec ct=s.st_ctimespec;
#else
    const struct timespec ct=s.st_ctim;
#endif
    int len=snprintf(expected+used,sizeof(expected)-used,"%s%llu:%llu:%llu:%llu",i?":":"",
        (unsigned long long)s.st_dev,(unsigned long long)s.st_ino,
        (unsigned long long)s.st_size,(unsigned long long)ct.tv_sec*1000000000ULL+ct.tv_nsec);
    if (len<=0 || (size_t)len+3>sizeof(expected)-used) return 0;
    used+=(size_t)len;
  }
  strcpy(expected+used,"\"}");
  return (size_t)n==used+2 && !memcmp(actual,expected,used+2);
}

/* Routing is already durably stopped before these bounded best-effort UI calls.
 * Replies establish LS2 acknowledgement only, never physical visibility. */
static int release_ui(struct close_detail *detail) {
  interrupted=0;
  if (split_overlay())
    (void)luna_timeout("luna://com.webos.applicationManager/closeByAppId",
                       SPLIT_OVERLAY,NULL,NULL,400);
  int closed=luna("luna://com.webos.applicationManager/closeByAppId",
                  "com.cleanyourtv.root.preview",NULL,detail);
  if (closed && detail) detail->result[0]=0;
  /* Embedded LG Home lives in the compositor. Revoking its QML lease leaves
   * the next Home pair with LG; launching a separate Home app is inapplicable. */
  if (cfg.embedded) return closed;
  int launched=luna("luna://com.webos.applicationManager/launch",
                    "com.webos.app.home",NULL,NULL);
  return closed && launched;
}
static int guard(const char *token,int input,int control,int ready,int seconds,int lock,int resumable,int reconnect,int wait_input,int boot_wait) {
  char why[64];
  if (!boot_matches || !hex32(token) || strcmp(token,cfg.token) ||
      !channel_fd(input,0) || !channel_fd(control,0) || !channel_fd(ready,1) ||
      input==control || input==ready || control==ready ||
      !separate_pipes(input,control) || !separate_pipes(input,ready) || !separate_pipes(control,ready) ||
      !stock_identity() ||
      latch_read(why)!=0 || active_read()!=0 || !volatile_ready()) {
    close(lock); return reply(0,1,"guard_refused");
  }
  strcpy(active.token,token); strcpy(active.boot,cfg.boot);
  active.pid=getpid(); active.start=process_start(active.pid); active.born=now_ms();
  /* A new explicit attempt owns fresh volatile evidence. Retire the prior
   * broker pulse under the state lock; even a same-token pre-guard pulse must
   * be renewed by an actual subscriber after this guardian starts. */
  int broker_retired=unlink(VOLATILE "/broker")==0 || errno==ENOENT;
  if (!broker_retired || !active.start || !active_write() || !pulse_write("health",0,0,0)) {
    stop("journal_failed"); close(lock); return reply(0,1,"journal_failed");
  }
  close(lock);
  signal(SIGTERM,on_signal); signal(SIGINT,on_signal); signal(SIGHUP,on_signal);
  signal(SIGQUIT,on_signal); signal(SIGUSR1,on_signal); signal(SIGUSR2,on_signal);
  signal(SIGALRM,on_signal); signal(SIGPIPE,SIG_IGN);
  fcntl(ready,F_SETFL,fcntl(ready,F_GETFL)|O_NONBLOCK);
  struct channel channels[2]; memset(channels,0,sizeof(channels));
  long long born=active.born;
  int armed=0;
  channels[0].recheck=(reconnect || wait_input) && !seconds;
  channels[0].wait_input=wait_input && !seconds;
  channels[0].boot_wait=boot_wait && !seconds;
  const char *reason=NULL;
  const char *timeout_key=NULL, *timeout_phase=NULL;
  while (!reason) {
    struct pollfd fds[2]={{input,POLLIN|POLLHUP,0},{control,POLLIN|POLLHUP,0}};
    int z=poll(fds,2,20);
    if (z<0 && errno!=EINTR) { reason="input_lost"; break; }
    for (int x=0;x<2 && !reason;x++)
      if (fds[x].revents) reason=consume_frame(fds[x].fd,&channels[x],x);
    if (reason) break;
    lock=lock_wait(3000);
    if (lock<0) { reason="state_busy"; break; }
    if (!same_config() || active_read()!=1 || active.pid!=(long)getpid() ||
        active.start!=process_start(getpid())) { close(lock); return reply(0,1,"stale_attempt"); }
    int pending_input=0;
    if (channels[0].checked || (!armed && wait_input && channels[0].ready)) {
      struct pollfd queued={input,POLLIN,0};
      pending_input=poll(&queued,1,0);
      if (pending_input<0 && errno!=EINTR) { close(lock); reason="input_lost"; break; }
      /* Process queued emergencies before either first activation or reattachment. */
      if (!pending_input && channels[0].checked) {
        if (channels[0].checked>channels[0].last && now_ms()-channels[0].checked<350) {
          channels[0].last=channels[0].checked;
          channels[0].waiting=0;
        }
        channels[0].checked=0;
      }
    }
    long long now=now_ms(), b=0,u=0; int unused=0;
    int broker=pulse_read("broker",&b,&u,&unused);
    if (interrupted) reason="signal";
    else if (latch_read(why)!=0) reason="external_stop";
    else if (!stock_identity()) reason="home_changed";
    else if (seconds && now-born>=seconds*1000LL) reason="trial_expired";
    else if (!armed && now-born>=2000) {
      /* Keep the durable stop used by retained activation recovery. The log
       * records which evidence was missing when the startup deadline elapsed. */
      reason="input_expired";
      timeout_key="activation_timeout_phase";
      if (!channels[0].ready || !fresh(channels[0].waiting ? channels[0].waiting : channels[0].last))
        timeout_phase=input_timeout_phase(&channels[0]);
      else if (!channels[1].ready || !fresh(channels[1].last)) timeout_phase="waiting-for-controller";
      else if (!broker || !fresh(b)) timeout_phase="waiting-for-broker";
      else timeout_phase="activation-deadline";
    }
    else if (input_expired(&channels[0], born, armed, now)) {
      reason="input_expired";
      timeout_key="input_timeout_phase";
      timeout_phase=input_timeout_phase(&channels[0]);
    }
    else if (now-(channels[1].ready ? channels[1].last:born)>=2000) reason="controller_expired";
    else if ((broker && !fresh(b) &&
              !broker_recoverable(b,armed && channels[0].recheck ? 3 : 0)) ||
             (!broker && (armed || !absent(VOLATILE "/broker") || now-born>=2000))) reason="broker_expired";
    if (!reason && !armed && !pending_input && channels[0].ready && (!channels[0].waiting || boot_wait) &&
        channels[1].ready && broker && fresh(b)) {
      char ack[80]; int n=snprintf(ack,sizeof(ack),"%s %s\n",boot_wait ? "SUPERVISED":"ARMED",token);
      /* A confirmed boot may start supervision with the route still suspended. */
      int mode=channels[0].waiting ? 2 : (channels[0].recheck ? 3 : 1);
      if (!pulse_write("health",channels[0].last,channels[1].last,mode) || write(ready,ack,(size_t)n)!=n)
        reason="ready_failed";
      else { armed=1; close(ready); ready=-1; }
    } else if (!reason) {
      int mode=armed && channels[0].recheck ? (!channels[0].waiting && fresh(channels[0].last) ? 3 : 2) : armed;
      long long input_pulse,control_pulse;
      int old_mode;
      int observed=pulse_read("health",&input_pulse,&control_pulse,&old_mode);
      if (armed && observed && old_mode==4) {
        struct pollfd queue={input,POLLIN,0};
        /* Health remains suspended until the guardian itself has drained input.
         * Lease readers never infer reattachment just from a timer expiring. */
        if (now<u || channels[0].len || poll(&queue,1,0)!=0) mode=4;
      }
      /* Identical pulses carry no new authority. Check live state each tick
       * so a broker suspension or an expired lease still takes effect now. */
      if ((!observed || old_mode!=mode || input_pulse!=channels[0].last ||
           control_pulse!=channels[1].last) &&
          !pulse_write("health",channels[0].last,channels[1].last,mode)) reason="journal_failed";
    }
    close(lock);
  }
  if (ready>=0) close(ready);
  lock=lock_wait(3000);
  if (lock<0) return reply(0,1,"recovery_busy");
  if (!same_config() || active_read()!=1 || active.pid!=(long)getpid() ||
      active.start!=process_start(getpid())) { close(lock); return reply(0,1,"stale_attempt"); }
  /* Once the reader reports the remote gone, the broker/controller may time
   * out before their pipes close during shutdown. Still require the init proof. */
  int waiting_transport_lost=channels[0].waiting &&
    (!strcmp(reason,"broker_expired") || !strcmp(reason,"controller_expired"));
  if (resumable && armed && (!strcmp(reason,"signal") || !strcmp(reason,"input_lost") ||
                            !strcmp(reason,"controller_lost") || waiting_transport_lost) &&
      pulse_write("health",0,0,0)) {
    /* Revoke launch authority before querying the init daemon. Keep reading the
     * emergency channels until the final durable reason is selected. */
    close(lock);
    if (normal_shutdown()) {
      struct pollfd fds[2]={{input,POLLIN,0},{control,POLLIN,0}};
      reason="normal_shutdown";
      for (int i=0;i<128;i++) {
        int result=poll(fds,2,0);
        if (result<0 || (fds[0].revents&(POLLERR|POLLNVAL)) || (fds[1].revents&(POLLERR|POLLNVAL))) {
          reason="shutdown_input_unverified";
          break;
        }
        if (!result || (!(fds[0].revents&POLLIN) && !(fds[1].revents&POLLIN))) break;
        for (int x=0;x<2;x++) {
          if (!(fds[x].revents&POLLIN)) continue;
          const char *queued=consume(fds[x].fd,&channels[x],x);
          if (queued && strcmp(queued,"input_lost") && strcmp(queued,"controller_lost")) {
            reason=queued;
            break;
          }
        }
        if (strcmp(reason,"normal_shutdown")) break;
        if (i==127) reason="shutdown_input_unverified";
      }
      if (!strcmp(reason,"normal_shutdown") && (channels[0].len || channels[1].len))
        reason="shutdown_input_unverified";
    }
    lock=lock_wait(3000);
    if (lock<0) return reply(0,1,"recovery_busy");
    if (!same_config() || active_read()!=1 || active.pid!=(long)getpid() ||
        active.start!=process_start(getpid())) { close(lock); return reply(0,1,"stale_attempt"); }
  }
  close(input); close(control);
  /* Restore owns UI release after this process has retired. */
  int delegated=latch_read(why)>0 && (!strcmp(why,"explicit_off") || !strcmp(why,"boot_recovery"));
  int ok=stop(reason);
  /* Identity is unchanged and this guardian is retiring. Keep records on error. */
  if (ok) ok=erase("active");
  if (ok && !delegated && strcmp(reason,"normal_shutdown")) {
    close(lock);
    effect_fd=private_lock("effect.lock",3000);
    if (effect_fd<0 || !release_ui(NULL)) { ok=0; reason="ui_release_failed"; }
    if (effect_fd>=0) { close(effect_fd); effect_fd=-1; }
    lock=lock_state();
    if (lock<0) return reply(0,0,"recovery_busy");
  }
  int rc=reply_with_detail(ok,1,reason,timeout_key,timeout_phase); close(lock); return rc;
}
static int restore(int lock, int routing_only) {
  /* Only classify a previously active attempt. A setup callback can also
   * restore a never-armed token. Both stops permanently revoke resumption. */
  const char *boot=getenv("CYTV_BOOT_RESTORE"), *token=getenv("CYTV_BOOT_ACTIVE_TOKEN");
  int recovering=boot && !strcmp(boot,"1") && token && !strcmp(token,cfg.token);
  int latched=stop(recovering ? "boot_recovery":"explicit_off");
  int jr=active_read();
  if (!latched || jr<0) { int rc=reply(0,1,"restore_blocked"); close(lock); return rc; }
  if (jr>0 && active_live()) {
    long pid=active.pid; unsigned long long start=active.start;
    /* Never signal a stored PID: /proc start checks cannot make kill atomic
     * with PID reuse on Linux 4.4. Durable stop is the retirement request. */
    close(lock);
    long long until=now_ms()+3000;
    while (now_ms()<until && process_start(pid)==start) poll(NULL,0,20);
    lock=lock_state();
    if (lock<0) return reply(0,1,"recovery_busy");
    if (!same_config() || process_start(pid)==start || active_read()<0) {
      int rc=reply(0,1,"retirement_failed"); close(lock); return rc;
    }
  }
  int ok=same_config() && active_read()>=0 && !active_live() && erase("active");
  struct close_detail detail={{0}};
  /* Let the reply report the actual latch, including an earlier sticky stop. */
  const char *reason=ok ? "none":"restore_blocked";
  if (ok) {
    close(lock);
    effect_fd=private_lock("effect.lock",3000);
    if (effect_fd<0) { ok=0; reason="effect_busy"; }
    else if (!routing_only && !release_ui(&detail)) { ok=0; reason="ui_release_failed"; }
    if (effect_fd>=0) { close(effect_fd); effect_fd=-1; }
    lock=lock_state();
    if (lock<0) return reply(0,0,"recovery_busy");
  }
  int rc=reply_with_detail(ok,1,reason,"close_result",detail.result[0] ? detail.result:NULL);
  close(lock);
  return rc;
}
int main(int argc,char **argv) {
  umask(077);
  /* Static implementation features only; no state, daemon or device access. */
  if (argc==2 && !strcmp(argv[1],"--capabilities")) {
    puts("{\"returnValue\":true,\"backend\":\"c1-native-gate\","
         "\"routing\":\"compositor-keyfilter-v1\",\"protocol\":1,"
         "\"resumable_guard\":true,\"boot_retirement\":true,"
         "\"shutdown_probes\":[\"systemd-is-system-running-v1\",\"upstart-shutdown-jobs-v1\"]}");
    return 0;
  }
  if (argc==2 && !strcmp(argv[1],"--selfcheck")) {
    int ok=hex32("0123456789abcdef0123456789abcdef") &&
           parse_proc_start("42 (guardian) S 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 12345 0\n")==12345;
    printf("{\"returnValue\":%s,\"backend\":\"c1-native-gate\",\"routing\":\"compositor-keyfilter-v1\",\"selfcheck\":true}\n",ok ? "true":"false");
    return !ok;
  }
  if (argc==3 && !strcmp(argv[1],"--home")) {
    signal(SIGTERM,on_signal); signal(SIGINT,on_signal); signal(SIGHUP,on_signal);
    signal(SIGQUIT,on_signal); signal(SIGPIPE,SIG_IGN);
    effect_fd=private_lock("effect.lock",3000);
    if (effect_fd<0) return reply(0,0,"effect_busy");
  }
  int boot_retire=argc==3 && !strcmp(argv[1],"--retire-boot");
  if (boot_retire) {
    effect_fd=private_lock("effect.lock",3000);
    if (effect_fd<0) return reply(0,0,"effect_busy");
  }
  int routing_only=argc==2 && !strcmp(argv[1],"--restore-routing");
  int restoring=routing_only || (argc==2 && !strcmp(argv[1],"--restore"));
  int lock=restoring ? lock_wait(4000):lock_state();
  if (lock<0) return reply(0,0,"state_untrusted");
  if (!config_read()) { memset(&cfg,0,sizeof(cfg)); close(lock); return reply(0,0,"config_invalid"); }
  if (argc==2 && !strcmp(argv[1],"--status")) {
    int rc=reply(1,1,"none"); close(lock); return rc;
  }
  if (argc==3 && !strcmp(argv[1],"--home")) {
    char why[64];
    if (!hex32(argv[2]) || strcmp(argv[2],cfg.token) || !boot_matches ||
        active_read()!=1 || latch_read(why)!=0 || !stock_identity() || !health()) {
      int rc=reply(0,1,"home_refused"); close(lock); return rc;
    }
    /* effect.lock serializes UI effects; state stays available to leases and
     * status while this bounded launch runs. Stops latch before waiting here. */
    close(lock);
    const char *failure="interrupted";
    long long deadline=now_ms()+2000;
    /* Boot and lifecycle returns need the full background even for Ribbon. */
    int overlay=!getenv("CYTV_LIFECYCLE_CARD") && split_overlay();
    int launched=!interrupted && luna("luna://com.webos.applicationManager/launch",
                                     overlay ? SPLIT_OVERLAY : "com.cleanyourtv.root.preview",&failure,NULL);
    lock=lock_state();
    if (lock<0) { close(effect_fd); effect_fd=-1; return reply(0,0,"recovery_busy"); }
    /* An explicit rejection admits one CARD retry within the original Home
     * budget. Ambiguous replies and a concurrent stop never retry. */
    if (overlay && !launched && !interrupted && !strcmp(failure,"launch-rejected") &&
        same_config() && active_read()==1 && latch_read(why)==0 && stock_identity() && health()) {
      int remaining=(int)(deadline-now_ms());
      if (remaining>0) {
        close(lock);
        launched=luna_timeout("luna://com.webos.applicationManager/launch",
                              "com.cleanyourtv.root.preview",&failure,NULL,remaining);
        lock=lock_state();
        if (lock<0) { close(effect_fd); effect_fd=-1; return reply(0,0,"recovery_busy"); }
      }
    }
    int stopped=latch_read(why);
    int current=!interrupted && stopped==0 && same_config();
    int ok=launched && current && health();
    if (launched && current && !ok && reconnecting()) {
      int rc=reply(0,1,"home_refused");
      close(lock); close(effect_fd); effect_fd=-1; return rc;
    }
    int release=!ok && stopped==0 && same_config() && stop("home_failed");
    if (release) {
      /* The stop already won. This optional private observation never
       * authorizes routing or changes the latch or UI release result. */
      char detail[160];
      if (launched) failure=current ? "post-launch-unhealthy":"interrupted";
      snprintf(detail,sizeof(detail),"%s %s %s\n",cfg.token,cfg.boot,failure);
      (void)save("home-failure",detail);
      close(lock); release_ui(NULL); lock=lock_state();
      if (lock<0) { close(effect_fd); effect_fd=-1; return reply(0,0,"recovery_busy"); }
    }
    int rc=reply(ok,1,ok ? "home_launched":"home_failed");
    close(lock); close(effect_fd); effect_fd=-1; return rc;
  }
  if (restoring) return restore(lock,routing_only);
  if (boot_retire) {
    /* Retire only a dead predecessor. A matching latch permits continuation
     * solely for a confirmed normal shutdown. */
    char why[64];
    int latched=latch_read(why);
    int ok=!strcmp(argv[2],cfg.token) && active_read()>=0 && !active_live() &&
           (latched==0 || (latched>0 && !strcmp(why,"normal_shutdown"))) &&
           stock_identity() && erase("active");
    int rc=reply(ok,1,ok && latched>0 ? "normal_shutdown":ok ? "boot_retired":"boot_retire_refused");
    close(lock); return rc;
  }
  int broker_retry=argc==3 && !strcmp(argv[1],"--lease-reconnect");
  if ((argc==2 && !strcmp(argv[1],"--lease")) || broker_retry) {
    if (broker_retry && strcmp(argv[2],cfg.token)) {
      int rc=reply(0,1,"lease_refused"); close(lock); return rc;
    }
    char why[64]; int jr=active_read(), stopped=latch_read(why);
    int ok=jr>=0 && stopped>=0;
    if (ok && !stopped && boot_matches && stock_identity() && volatile_ready()) {
      if (jr==0 && !broker_retry) {
        /* Compositor subscribes before guard creation; no invented guardian. */
        strcpy(active.token,cfg.token);
        ok=pulse_write("broker",now_ms(),0,0);
      } else if (active_live()) {
        long long i,c,b,u; int armed,unused;
        int h=pulse_read("health",&i,&c,&armed);
        int prior=pulse_read("broker",&b,&u,&unused);
        int expired=prior && !fresh(b);
        int recovering=h && expired && broker_recoverable(b,armed);
        if (broker_retry && (!h || !prior || !broker_recoverable(b,armed))) {
          int rc=reply(0,1,"lease_refused"); close(lock); return rc;
        }
        if (!h || (armed && (!fresh(c) || (armed==1 && !fresh(i)))) ||
            (expired && !recovering) ||
            (!prior && (armed || !absent(VOLATILE "/broker") || now_ms()-active.born>=2000))) {
          ok=stop("lease_expired");
        } else {
          long long now=now_ms();
          /* Leave one full emergency gesture window after broker renewal.
           * The observer continues consuming input and the stop latch wins. */
          int reattach=(recovering || broker_retry) && u<=now;
          ok=(!reattach || pulse_write("health",i,c,4)) &&
             pulse_write("broker",now,reattach ? now+2000 : (prior ? u : 0),0);
        }
      }
    }
    int rc=reply(ok,1,"none"); close(lock); return rc;
  }
  int boot_wait=argc==7 && !strcmp(argv[1],"--guard-boot-wait-input");
  int resumable=boot_wait || (argc==7 && (!strcmp(argv[1],"--guard-resumable") ||
                            !strcmp(argv[1],"--guard-resumable-reconnect") ||
                            !strcmp(argv[1],"--guard-resumable-wait-input")));
  int reconnect=argc==7 && (!strcmp(argv[1],"--guard-reconnect") ||
                             !strcmp(argv[1],"--guard-resumable-reconnect"));
  int wait_input=boot_wait || (argc==7 && (!strcmp(argv[1],"--guard-wait-input") ||
                             !strcmp(argv[1],"--guard-resumable-wait-input")));
  if (argc==7 && (!strcmp(argv[1],"--guard") || resumable || reconnect || wait_input)) {
    unsigned long long values[4];
    for (int x=0;x<4;x++) {
      char *s=argv[x+3]; errno=0;
      if (!digits(s,strlen(s))) { close(lock); return reply(0,1,"arguments_invalid"); }
      values[x]=strtoull(s,NULL,10);
      if (errno || values[x]>INT_MAX) { close(lock); return reply(0,1,"arguments_invalid"); }
    }
    if (values[3]>60 || (boot_wait && values[3])) { close(lock); return reply(0,1,"arguments_invalid"); }
    return guard(argv[2],(int)values[0],(int)values[1],(int)values[2],(int)values[3],lock,resumable,reconnect,wait_input,boot_wait);
  }
  int rc=reply(0,1,"arguments_invalid"); close(lock); return rc;
}
