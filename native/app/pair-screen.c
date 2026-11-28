// SDL2 public video, renderer and focused-window input API. Resolve the TV's
// own SDL2 at runtime so desktop builds need only the existing Zig compiler.
#include <dlfcn.h>
#include <fcntl.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>

typedef struct Window Window;
typedef struct Renderer Renderer;
typedef struct Surface Surface;
typedef struct Texture Texture;
typedef struct Reader Reader;
typedef struct { int x, y, w, h; } Rect;
/* The stock webOS SDL2 ABI adds inputSource after windowID for keyboard
 * events (webosbrew/meta-lg-webos-ndk, webos-input-structs.patch). */
typedef union {
    uint32_t type;
    struct {
        uint32_t type, time, window, inputSource;
        uint8_t state, repeat, pad[2];
        int32_t scancode, key;
    } keyboard;
    struct { uint32_t type, time, window, mouse; uint8_t button, state, clicks, pad; int x, y; } pointer;
    uint64_t alignment;
    uint8_t storage[64];
} Event;
_Static_assert(offsetof(Event, keyboard.repeat) == 17, "webOS SDL keyboard repeat offset");
_Static_assert(offsetof(Event, keyboard.key) == 24, "webOS SDL keyboard keycode offset");
static struct {
    int (*Init)(uint32_t);
    void (*Quit)(void);
    Window *(*CreateWindow)(const char *, int, int, int, int, uint32_t);
    uint32_t (*GetWindowID)(Window *);
    Window *(*GetKeyboardFocus)(void);
    Window *(*GetMouseFocus)(void);
    Renderer *(*CreateRenderer)(Window *, int, uint32_t);
    int (*RenderSetLogicalSize)(Renderer *, int, int);
    Reader *(*RWFromFile)(const char *, const char *);
    Surface *(*LoadBMP_RW)(Reader *, int);
    Texture *(*CreateTextureFromSurface)(Renderer *, Surface *);
    void (*FreeSurface)(Surface *);
    int (*SetRenderDrawColor)(Renderer *, uint8_t, uint8_t, uint8_t, uint8_t);
    int (*RenderClear)(Renderer *);
    int (*RenderCopy)(Renderer *, Texture *, const Rect *, const Rect *);
    void (*RenderPresent)(Renderer *);
    int (*PollEvent)(Event *);
    void (*Delay)(uint32_t);
} sdl;

static int load_sdl(void) {
    void *library = dlopen("libSDL2-2.0.so.0", RTLD_NOW | RTLD_LOCAL);
    if (!library) return 0;
#define LOAD(name) do { sdl.name = dlsym(library, "SDL_" #name); if (!sdl.name) return 0; } while (0)
    LOAD(Init); LOAD(Quit); LOAD(CreateWindow); LOAD(GetWindowID); LOAD(GetKeyboardFocus);
    LOAD(GetMouseFocus); LOAD(CreateRenderer); LOAD(RenderSetLogicalSize); LOAD(RWFromFile);
    LOAD(LoadBMP_RW); LOAD(CreateTextureFromSurface); LOAD(FreeSurface); LOAD(SetRenderDrawColor);
    LOAD(RenderClear); LOAD(RenderCopy); LOAD(RenderPresent); LOAD(PollEvent); LOAD(Delay);
#undef LOAD
    return 1;
}
enum { WIDTH = 960, HEIGHT = 540, ROW = 146 };
static int row_for(char state) {
    const char *states = "crwdf";
    const char *p = strchr(states, state);
    return p && state ? (int)(p - states) : -1;
}
static void say(const char *action) { puts(action); fflush(stdout); }
int main(int argc, char **argv) {
    if (!load_sdl() || sdl.Init(0x20) != 0) return 2; /* SDL_INIT_VIDEO */
    atexit(sdl.Quit);
    Window *window = sdl.CreateWindow("Home Helper", 0, 0, 1920, 1080, 1); /* SDL_WINDOW_FULLSCREEN */
    if (!window) return 2;
    Renderer *renderer = sdl.CreateRenderer(window, -1, 0);
    if (!renderer || sdl.RenderSetLogicalSize(renderer, WIDTH, HEIGHT) != 0) return 2;
    const char *art = argc == 2 && !strcmp(argv[1], "ru") ? "pair-ru.bmp" : "pair-en.bmp";
    Reader *reader = sdl.RWFromFile(art, "rb");
    if (!reader) return 2;
    Surface *bitmap = sdl.LoadBMP_RW(reader, 1);
    if (!bitmap) return 2;
    Texture *sheet = sdl.CreateTextureFromSurface(renderer, bitmap);
    sdl.FreeSurface(bitmap);
    if (!sheet || fcntl(0, F_SETFL, O_NONBLOCK) == -1) return 2;
    const uint32_t id = sdl.GetWindowID(window);
    char state = 'c'; int dirty = 1, announced = 0, pressed = 0;
    for (;;) {
        char incoming[16]; ssize_t n = read(0, incoming, sizeof incoming);
        if (n == 0 || (n < 0 && errno != EINTR && errno != EAGAIN)) return 0;
        for (ssize_t i = 0; i < n; i++) {
            if (incoming[i] == 'x') return 0;
            if (row_for(incoming[i]) >= 0) { state = incoming[i]; dirty = 1; }
        }
        if (dirty) {
            Rect header = {0, 0, WIDTH, 125}, dst = {0, 58, WIDTH, 125};
            Rect src = {0, 125 + ROW*row_for(state), WIDTH, ROW}, body = {0, 196, WIDTH, ROW};
            sdl.SetRenderDrawColor(renderer, 25, 26, 31, 255); sdl.RenderClear(renderer);
            if (sdl.RenderCopy(renderer, sheet, &header, &dst) || sdl.RenderCopy(renderer, sheet, &src, &body)) return 2;
            sdl.RenderPresent(renderer); dirty = 0;
        }
        Window *focus = sdl.GetKeyboardFocus();
        if (!announced && (focus == window || sdl.GetMouseFocus() == window)) { say("visible"); announced=1; }
        Event e;
        while (sdl.PollEvent(&e)) {
            if (e.type == 0x100) return 0; /* SDL_QUIT */
            if (e.type == 0x200) { dirty = 1; if (sdl.GetKeyboardFocus()!=window) pressed=0; }
            int selectable = state == 'r' || state == 'd';
            if ((e.type == 0x300 || e.type == 0x301) && e.keyboard.window == id && sdl.GetKeyboardFocus() == window) {
                int key = e.keyboard.key;
                if (e.type == 0x300 && (key == 27 || key == 8 || key == 1073742094)) return 0;
                if (key == 13 || key == 1073741912) {
                    if (e.type == 0x300 && !e.keyboard.repeat) pressed = selectable;
                    if (e.type == 0x301 && pressed && selectable) { say("pair"); state='w'; dirty=1; }
                    if (e.type == 0x301) pressed=0;
                }
            }
            if (e.type == 0x402 && e.pointer.window == id && e.pointer.button == 1 &&
                sdl.GetMouseFocus() == window && selectable && e.pointer.x >= 64 && e.pointer.x < 600 &&
                e.pointer.y >= 281 && e.pointer.y < 337) {
                say("pair"); state='w'; dirty=1;
            }
        }
        sdl.Delay(16);
    }
}
