/* Local ABI bridge to the exact firmware Qt without starting TV hardware. */
extern void *dlopen(const char *, int);
extern void *dlsym(void *, const char *);
extern char *dlerror(void);
extern long write(int, const void *, unsigned long);

__asm__(".text\n"
        ".global _start\n"
        ".type _start,%function\n"
        "_start:\n"
        "ldr r0,[sp]\n"
        "add r1,sp,#4\n"
        "bl harness\n"
        "mov r7,#248\n"
        "svc #0\n");

static char app[4096] __attribute__((aligned(16)));
static char engine[4096] __attribute__((aligned(16)));

static void emit(const char *msg) {
    unsigned length = 0;
    while (msg[length]) length++;
    write(2, msg, length);
    write(2, "\n", 1);
}

int harness(int argc, char **argv) {
    if (argc != 2) return 10;
    char *qt_argv[] = {argv[0], "-platform", "minimal", 0};
    int qt_argc = 3;
    void *gui = dlopen("libQt5Gui.so.5", 0x102);
    if (!gui) { emit(dlerror()); return 11; }
    void (*gui_ctor)(void *, int *, char **, int) =
        dlsym(gui, "_ZN15QGuiApplicationC1ERiPPci");
    if (!gui_ctor) { emit(dlerror()); return 12; }
    gui_ctor(app, &qt_argc, qt_argv, 0x050602);
    emit("qt-gui-initialized");
    void *compositor = dlopen("libWebOSCoreCompositor.so.0", 0x102);
    if (!compositor) { emit(dlerror()); return 13; }
    void (*register_types)(void) = dlsym(compositor, "_ZN19WebOSCoreCompositor13registerTypesEv");
    if (!register_types) { emit(dlerror()); return 14; }
    register_types();
    emit("stock-qml-types-registered");
    void *qml = dlopen("libQt5Qml.so.5", 0x102);
    if (!qml) { emit(dlerror()); return 15; }
    void (*qml_ctor)(void *, void *, void *) =
        dlsym(qml, "_ZN21QQmlApplicationEngineC1ERK7QStringP7QObject");
    void *(*ascii)(const char *, int) = dlsym(gui, "_ZN7QString16fromAscii_helperEPKci");
    int (*exec)(void) = dlsym(gui, "_ZN16QCoreApplication4execEv");
    if (!qml_ctor || !ascii || !exec) { emit(dlerror()); return 16; }
    void *qstring = ascii(argv[1], -1);
    qml_ctor(engine, &qstring, 0);
    emit("qml-loaded");
    return exec();
}
