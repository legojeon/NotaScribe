set -e
lld=$(find "$HOME/.rustup/toolchains" -name rust-lld | head -1)
for lib in kernel32 user32; do "$lld" -flavor link /lib /def:$lib.def /machine:x64 /out:$lib.lib; done
clang -target x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -O1 -c ../../desktop/launcher.c -o launcher.obj
"$lld" -flavor link /subsystem:windows /machine:x64 /entry:mainCRTStartup /nodefaultlib /out:NotaScribe.exe launcher.obj kernel32.lib user32.lib icon.res
file NotaScribe.exe
