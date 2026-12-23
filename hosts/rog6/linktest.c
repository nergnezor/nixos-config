#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#define ROOT "/data/data/com.termux.nix/files/home/rog-services/arr/WD/"
#define CHECK(x)                                                               \
  if (!(x)) {                                                                  \
    perror(#x);                                                                \
    goto cleanup;                                                              \
  }
int main(void) {
  char a[500], b[500], bad[500], c[500];
  const char *role = getenv("WD_LIBRARY");
  if (!role || (strcmp(role, "film") && strcmp(role, "tv")))
    return 64;
  snprintf(a, sizeof a, ROOT "download/%s/.link-å %d", role, getpid());
  snprintf(b, sizeof b, ROOT "%s/.link-å %d", role, getpid());
  snprintf(c, sizeof c, ROOT "%s/.other-%d", role, getpid());
  snprintf(bad, sizeof bad, ROOT "%s/.wrong-%d",
           strcmp(role, "film") ? "film" : "tv", getpid());
  int result = 1, linked = 0, other = 0;
  int fd = open(a, O_CREAT | O_RDWR | O_EXCL, 0600);
  if (fd < 0)
    return 2;
  CHECK(write(fd, "abc", 3) == 3)
  CHECK(!close(fd))
  CHECK(!link(a, b))
  linked = 1;
  CHECK(link(a, bad) < 0 && errno == EROFS)
  struct stat u, v;
  CHECK(!stat(a, &u) && !stat(b, &v))
  printf("%s ino=%lu/%lu links=%u/%u\n", role, u.st_ino, v.st_ino, u.st_nlink,
         v.st_nlink);
  CHECK(u.st_ino == v.st_ino && u.st_nlink == 2 && v.st_nlink == 2)
  fd = open(c, O_CREAT | O_RDWR | O_EXCL, 0600);
  CHECK(fd >= 0)
  other = 1;
  CHECK(!close(fd))
  CHECK(link(c, b) < 0)
  CHECK(!unlink(a))
  a[0] = 0;
  CHECK(!stat(b, &v) && v.st_nlink == 1 && v.st_size == 3)
  fd = open(b, O_RDONLY);
  char buf[3];
  CHECK(fd >= 0 && read(fd, buf, 3) == 3 && !memcmp(buf, "abc", 3))
  CHECK(!close(fd))
  result = 0;
cleanup:
  if (a[0])
    unlink(a);
  if (linked)
    unlink(b);
  if (other)
    unlink(c);
  return result;
}
