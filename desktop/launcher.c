/* Minimal Windows GUI launcher. Always resolve the interpreter beside this file. */
typedef unsigned short W;
typedef unsigned long D;
typedef void *H;
#define DLL __declspec(dllimport)
DLL D GetModuleFileNameW(H,W*,D);
DLL int CreateProcessW(const W*,W*,H,H,int,D,H,const W*,H,H);
DLL int MessageBoxW(H,const W*,const W*,D);
DLL int CloseHandle(H);
DLL void ExitProcess(D);
static W path[32768], cmd[32768];
static D startup[26];
static H proc[3];
void mainCRTStartup(void) {
    D n=GetModuleFileNameW(0,path,32768);
    if(!n || n>=32680) { ExitProcess(1); return; }
    while(n && path[n-1]!=L'\\') n--;
    const W *part=L"runtime\\pythonw.exe";
    for(D i=0;part[i];i++) path[n++]=part[i];
    path[n]=0;
    cmd[0]=L'"';
    for(D i=0;i<n;i++) cmd[i+1]=path[i];
    part=L"\" -X utf8 -B app.py";
    for(D i=0;part[i];i++) cmd[n+1+i]=part[i];
    static W cwd[32768];
    for(D i=0;i<n-12;i++) cwd[i]=path[i];
    startup[0]=104;
    if(!CreateProcessW(path,cmd,0,0,0,0,0,cwd,startup,proc)) {
        MessageBoxW(0,L"Keep the runtime folder next to NotaScribe.exe.",L"NotaScribe",16);
        ExitProcess(1);
    }
    CloseHandle(proc[1]); CloseHandle(proc[0]); ExitProcess(0);
}
