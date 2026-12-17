// SPDX-License-Identifier: MIT
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <stdlib.h>
#include <errno.h>

static DWORD index_next, hits, selected;
static LONG primary, x, y, width, height;

static BOOL CALLBACK check(HMONITOR mon, HDC dc, LPRECT r, LPARAM data)
{
    MONITORINFO info = {0};
    info.cbSize = sizeof(info);
    if (!GetMonitorInfoA(mon, &info)) return FALSE;
    if (r->left == x && r->top == y && r->right - r->left == width &&
        r->bottom - r->top == height &&
        (info.dwFlags & MONITORINFOF_PRIMARY) == (DWORD)primary) {
        selected = index_next;
        ++hits;
    }
    ++index_next;
    return TRUE;
}

int main(int argc, char **argv)
{
    LONG *args[] = {&primary, &x, &y, &width, &height};
    if (argc != 6) return 1;
    for (int i = 0; i < 5; ++i) {
        char *end;
        errno = 0;
        *args[i] = strtol(argv[i+1], &end, 10);
        if (errno || end == argv[i+1] || *end) return 1;
    }
    if ((primary != 0 && primary != 1) || width <= 0 || height <= 0) return 1;
    SetProcessDPIAware();
    if (!EnumDisplayMonitors(NULL, NULL, check, 0) || hits != 1) return 2;

    HKEY key;
    if (RegOpenKeyExA(HKEY_CURRENT_USER, "Software\\Gryphline\\Endfield", 0,
                      KEY_QUERY_VALUE | KEY_SET_VALUE, &key)) return 3;
    const char *name = "UnitySelectMonitor_h17969598";
    DWORD old = 0, type = 0, size = sizeof(old);
    LSTATUS ret = RegQueryValueExA(key, name, NULL, &type, (BYTE *)&old, &size);
    if (!ret && type == REG_DWORD && size == sizeof(old)) {
        if (old != selected)
            ret = RegSetValueExA(key, name, 0, REG_DWORD, (BYTE *)&selected, sizeof(selected));
    } else {
        ret = ERROR_INVALID_DATA;
    }
    RegCloseKey(key);
    return ret ? 4 : 0;
}
