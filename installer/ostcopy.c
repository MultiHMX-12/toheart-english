#include <windows.h>
#include <wchar.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NTRACKS 34
#define MAXF 256

static const wchar_t *AUDIO[] = { L".flac", L".mp3", L".ogg", L".oga", L".opus", L".wav", L".wma", L".m4a", L".aac",
                                  L".ape", L".wv", L".mpc", L".tta", L".mp2", L".aif", L".aiff", NULL };

static int cmp_name(const void *a, const void *b)
{
    return _wcsicmp(*(wchar_t *const *)a, *(wchar_t *const *)b);
}

static int list_audio(const wchar_t *dir, wchar_t **names)
{
    wchar_t pat[MAX_PATH]; WIN32_FIND_DATAW fd; int n = 0;
    swprintf(pat, MAX_PATH, L"%ls\\*", dir);
    HANDLE h = FindFirstFileW(pat, &fd);
    if (h == INVALID_HANDLE_VALUE) return 0;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        const wchar_t *e = wcsrchr(fd.cFileName, L'.');
        if (!e) continue;
        for (int i = 0; AUDIO[i]; i++)
            if (!_wcsicmp(e, AUDIO[i])) {
                if (n < MAXF) names[n++] = _wcsdup(fd.cFileName);
                break;
            }
    } while (FindNextFileW(h, &fd));
    FindClose(h);
    qsort(names, n, sizeof *names, cmp_name);
    return n;
}

static int check_ini(const wchar_t *game)
{
    wchar_t p[MAX_PATH], w[MAX_PATH], f[2 * MAX_PATH];
    char buf[64 * 1024], *line, *ctx = NULL;
    swprintf(p, MAX_PATH, L"%ls\\_inmm.ini", game);
    FILE *fp = _wfopen(p, L"rb");
    if (!fp) return 0;
    size_t n = fread(buf, 1, sizeof buf - 1, fp);
    fclose(fp);
    buf[n] = 0;
    int tracks = 0;
    for (line = strtok_r(buf, "\r\n", &ctx); line; line = strtok_r(NULL, "\r\n", &ctx)) {
        while (*line == ' ' || *line == '\t') line++;
        size_t l = strlen(line);
        while (l && (line[l - 1] == ' ' || line[l - 1] == '\t')) line[--l] = 0;
        if (!l || *line == ';' || *line == '[') continue;
        if (!MultiByteToWideChar(CP_ACP, 0, line, -1, w, MAX_PATH)) return 0;
        if (w[0] && w[1] == L':') wcscpy(f, w);
        else swprintf(f, 2 * MAX_PATH, L"%ls\\%ls", game, w);
        if (GetFileAttributesW(f) == INVALID_FILE_ATTRIBUTES) return 0;
        tracks++;
    }
    return tracks;
}

int WINAPI wWinMain(HINSTANCE hi, HINSTANCE hp, LPWSTR cmd, int show)
{
    int argc; wchar_t **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    wchar_t *names[MAXF];
    (void)hi; (void)hp; (void)cmd; (void)show;
    if (argc == 3 && !wcscmp(argv[1], L"--check"))
        return list_audio(argv[2], names);
    if (argc == 3 && !wcscmp(argv[1], L"--ini"))
        return check_ini(argv[2]);
    if (argc != 3) return 100;

    const wchar_t *ost = argv[1], *game = argv[2];
    if (list_audio(ost, names) != NTRACKS) return 101;
    wchar_t cd[MAX_PATH], a[MAX_PATH], b[MAX_PATH];
    swprintf(cd, MAX_PATH, L"%ls\\CD", game);
    CreateDirectoryW(cd, NULL);
    char ini[NTRACKS * 24 + 1] = "";
    for (int i = 0; i < NTRACKS; i++) {
        const wchar_t *e = wcsrchr(names[i], L'.');
        swprintf(a, MAX_PATH, L"%ls\\%ls", ost, names[i]);
        swprintf(b, MAX_PATH, L"%ls\\%02d%ls", cd, i + 1, e);
        SetFileAttributesW(b, FILE_ATTRIBUTE_NORMAL);
        if (!CopyFileW(a, b, FALSE)) return 102;
        char line[24];
        snprintf(line, sizeof line, "CD\\%02d%.6ls\r\n", i + 1, e);
        strcat(ini, line);
    }
    swprintf(a, MAX_PATH, L"%ls\\_inmm.ini", game);
    SetFileAttributesW(a, FILE_ATTRIBUTE_NORMAL);
    FILE *f = _wfopen(a, L"wb");
    if (!f) return 103;
    size_t n = strlen(ini), w = fwrite(ini, 1, n, f);
    fclose(f);
    return w == n ? 0 : 104;
}
