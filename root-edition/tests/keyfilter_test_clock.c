/* Only the multi-process ordering cases opt into this fixture. */
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static int fixture_clock_gettime(clockid_t id, struct timespec *value) {
  if (id == CLOCK_MONOTONIC) {
    int saved_errno = errno;
    FILE *clock_file = fopen(FIXTURE_ROOT "/clock", "r");
    if (clock_file) {
      long long ms;
      if (fscanf(clock_file, "%lld", &ms) != 1 || ms < 0)
        abort();
      fclose(clock_file);
      value->tv_sec = ms / 1000;
      value->tv_nsec = (ms % 1000) * 1000000;
      errno = saved_errno;
      return 0;
    }
    if (errno != ENOENT)
      abort();
    errno = saved_errno;
  }
  return clock_gettime(id, value);
}

#define clock_gettime fixture_clock_gettime
#include "../gate/keyfilter.c"
