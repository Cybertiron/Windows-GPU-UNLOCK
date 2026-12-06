"""Local patch (2026-12-03): wrapper loads and starts a second hash-pinned child (Zotac)
after the first child (FE) returned success. Backup: handoff.c.bak-presecond."""
import sys
from pathlib import Path

p = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK\internal-boot\boot\handoff.c")
s = p.read_text(encoding="utf-8")
if "GU_LOCAL_SECOND_CHILD" in s:
    sys.exit("already patched")
BS = "\\\\"  # the two backslash characters as they appear in the C source


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"anchor count {s.count(old)}: {old[:70]!r}")
    s = s.replace(old, new)


rep("""#ifndef GU_DIAGNOSTIC_ONLY
static EFI_HANDLE UnlockImage;
#endif""", """#ifndef GU_DIAGNOSTIC_ONLY
static EFI_HANDLE UnlockImage;
#endif
#ifdef GU_LOCAL_SECOND_CHILD
/* Local (not upstream, 2026-12-03): two-card board. A second exact-card child
 * (other bus, no display) is hash-pinned here and started after the first child
 * returned success. Its result never stops Windows: a child that cannot return
 * from a proven-safe state halts itself instead of returning. */
#if !defined(GU_HEADLESS_RESEARCH) || !defined(GU_FULL_UNLOCK) || !defined(GU_UNLOCK2_SHA256) || !defined(GU_UNLOCK2_BYTES)
#error GU_LOCAL_SECOND_CHILD needs the headless full build and a second child contract
#endif
static EFI_HANDLE UnlockImage2;
#endif""")

name2 = f'L"{BS}EFI{BS}WindowsGPUUnlock{BS}UNLOCK-HEADLESS-2.EFI"'
loader2 = f"""#ifdef GU_LOCAL_SECOND_CHILD
static EFI_STATUS LoadChild2(VOID) {{
  EFI_FILE_PROTOCOL *file=NULL;
  EFI_STATUS s=Root->Open(Root,&file,{name2},EFI_FILE_MODE_READ,0);
  if(s!=EFI_SUCCESS || !file)return EFI_NOT_FOUND;
  union {{EFI_FILE_INFO info;UINT8 bytes[512];}} metadata;UINTN bytes=sizeof(metadata);
  s=file->GetInfo(file,&InfoGuid,&bytes,&metadata);
  UINT8 *data=NULL;
  if(s==EFI_SUCCESS && (bytes<sizeof(EFI_FILE_INFO) || bytes>sizeof(metadata) ||
     metadata.info.Size<sizeof(EFI_FILE_INFO) || metadata.info.Size>bytes ||
     metadata.info.FileSize!=GU_UNLOCK2_BYTES || (metadata.info.Attribute&EFI_FILE_DIRECTORY)))s=EFI_BAD_BUFFER_SIZE;
  if(s==EFI_SUCCESS)s=Table->BootServices->AllocatePool(EfiBootServicesData,GU_UNLOCK2_BYTES,(VOID **)&data);
  if(s==EFI_SUCCESS && !data)s=EFI_OUT_OF_RESOURCES;
  if(s==EFI_SUCCESS) {{
    bytes=GU_UNLOCK2_BYTES;s=file->Read(file,&bytes,data);
    if(s==EFI_SUCCESS && bytes!=GU_UNLOCK2_BYTES)s=EFI_END_OF_FILE;
  }}
  EFI_STATUS closed=file->Close(file);if(s==EFI_SUCCESS)s=closed;
  if(s==EFI_SUCCESS && !GuHashMatches(data,GU_UNLOCK2_BYTES,GU_UNLOCK2_SHA256))s=EFI_CRC_ERROR;
  EFI_DEVICE_PATH_PROTOCOL *path=NULL;
  if(s==EFI_SUCCESS)s=FilePath(OwnDevice,{name2},&path);
  /* Execute the verified in-memory bytes; never re-open between hash and load. */
  if(s==EFI_SUCCESS)s=Table->BootServices->LoadImage(FALSE,Self,path,data,GU_UNLOCK2_BYTES,&UnlockImage2);
  if(path)Table->BootServices->FreePool(path);
  if(data)Table->BootServices->FreePool(data);
  if(s!=EFI_SUCCESS)return s;
  EFI_LOADED_IMAGE_PROTOCOL *loaded=NULL;
  s=Table->BootServices->HandleProtocol(UnlockImage2,&LoadedGuid,(VOID **)&loaded);
  if(s!=EFI_SUCCESS || !loaded || loaded->DeviceHandle!=OwnDevice)return EFI_COMPROMISED_DATA;
  return EFI_SUCCESS;
}}
#endif
"""
rep("static EFI_STATUS LoadUnlock(VOID) {\n", loader2 + "static EFI_STATUS LoadUnlock(VOID) {\n")

rep("""  s=LoadUnlock();if(s!=EFI_SUCCESS)return s;
#endif""", """  s=LoadUnlock();if(s!=EFI_SUCCESS)return s;
#ifdef GU_LOCAL_SECOND_CHILD
  s=LoadChild2();if(Record(NULL,"second-child-load",s)!=EFI_SUCCESS)return EFI_DEVICE_ERROR;
  if(s!=EFI_SUCCESS)return s;
#endif
#endif""")

rep("""static EFI_STATUS Unlock(VOID *Context) {
  (void)Context;
  return Table->BootServices->StartImage(UnlockImage,NULL,NULL);
}""", """static EFI_STATUS Unlock(VOID *Context) {
  (void)Context;
#ifdef GU_LOCAL_SECOND_CHILD
  EFI_STATUS first=Table->BootServices->StartImage(UnlockImage,NULL,NULL);
  if(first!=EFI_SUCCESS)return first;
  EFI_STATUS r=Record(NULL,"first-unlock-return",first);if(r!=EFI_SUCCESS)return r;
  EFI_STATUS second=Table->BootServices->StartImage(UnlockImage2,NULL,NULL);
  r=Record(NULL,"second-unlock-return",second);if(r!=EFI_SUCCESS)return r;
  return EFI_SUCCESS;
#else
  return Table->BootServices->StartImage(UnlockImage,NULL,NULL);
#endif
}""")

p.with_suffix(".c.bak-presecond").write_text(p.read_text(encoding="utf-8"), encoding="utf-8", newline="")
p.write_text(s, encoding="utf-8", newline="")
print("patched handoff.c")
