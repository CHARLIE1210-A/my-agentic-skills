# File Classification Reference

Use this table during Phase 2 (CLASSIFY). Match by extension first; fall back to
filename patterns; fall back to Uncategorized when uncertain.

---

## 1. Projects

Assign to Projects when files clearly belong to a software project, design project,
or structured work-in-progress workspace.

**Extensions / Patterns:**
```
Code source  : .py .js .ts .jsx .tsx .java .c .cpp .cs .go .rb .php .swift .kt
               .rs .lua .r .m .vb .asm .h .hpp
Web          : .html .htm .css .scss .sass .less .vue .svelte
Data/Config  : .json .yaml .yml .toml .xml .env .config .cfg .properties
Build/Project: .sln .csproj .vbproj .xcodeproj .gradle .cmake CMakeLists.txt
               Makefile Dockerfile .dockerignore .gitignore .editorconfig
               package.json requirements.txt Pipfile pyproject.toml composer.json
               pom.xml build.gradle
Notebooks    : .ipynb
```

**Name patterns:** Files inside folders named `src/`, `lib/`, `dist/`, `build/`,
any folder containing `.git/`.

---

## 2. Documents

General-purpose text documents, reports, forms, spreadsheets, and presentations.

```
Office/Text  : .doc .docx .odt .rtf .txt .md .rst .tex .wpd
Spreadsheets : .xls .xlsx .ods .csv .tsv
Presentations: .ppt .pptx .odp .key
PDF          : .pdf
eBook/Ref    : .epub .mobi .fb2 .djvu
Notes        : .one .onenote .note .joplin .org
Data export  : .vcf .ics
```

---

## 3. Learning Material

Educational content, courses, tutorials, textbooks, and study resources.

**Classify as Learning Material if the filename contains:**
- `course`, `tutorial`, `lesson`, `lecture`, `chapter`, `module`, `exercise`,
  `homework`, `assignment`, `quiz`, `exam`, `study`, `notes`, `syllabus`,
  `curriculum`, `training`, `workshop`

**And the extension is one of:**
```
.pdf .doc .docx .ppt .pptx .mp4 .mkv .avi .mov .mp3 .m4a .epub .mobi .txt .md
```

If the filename suggests learning AND the extension is a video/audio/document type,
prefer Learning Material over the generic category. When uncertain, use Documents
or the base media category.

---

## 4. Images

```
Common       : .jpg .jpeg .png .gif .bmp .tiff .tif .webp .heic .heif .avif
Vector/Design: .svg .ai .eps .sketch .fig .xd .psd .psb .xcf .indd
Raw/Camera   : .raw .cr2 .cr3 .nef .arw .dng .orf .rw2 .raf
Icons        : .ico .icns
```

---

## 5. Videos

```
Common       : .mp4 .mkv .avi .mov .wmv .flv .webm .m4v .3gp .ogv .ts .mts .m2ts
Editing      : .prproj .aep .fcpx .kdenlive .blend (animation)
Captions     : .srt .vtt .ass .ssa  (move alongside their video if possible)
```

---

## 6. Audio

```
Common       : .mp3 .wav .flac .aac .ogg .m4a .wma .opus .aiff .alac
Project/DAW  : .als .logic .ptx .flp .rpp .reason .cpr .band
Midi         : .mid .midi
```

---

## 7. Archives

```
Compressed   : .zip .rar .7z .tar .gz .bz2 .xz .lz4 .zst
Disk images  : .iso .img .dmg .vhd .vmdk
Package      : .deb .rpm .pkg .apk .ipa (treat as archive, not executable)
```

---

## 8. Uncategorized

Assign anything not matched above to Uncategorized. Common examples:
```
.dat .bin .bak .tmp .log .lock .db .sqlite .accdb .mdb
.torrent .crdownload .part .download
.plist .reg
Unknown or custom extensions
```

Always include a brief reason in the plan: e.g., `"Unknown extension .dat"`.

---

## Do-Not-Touch Extensions (skip silently, log as skipped)

```
Executables  : .exe .bat .cmd .com .msi .msp .msu .ps1 .psm1 .psd1 .vbs .vbe
               .js (only if in system paths) .scr .pif .hta .cpl .ocx
System       : .sys .dll .drv .inf .cat .mui .msc .lnk .url
Installers   : .appx .appxbundle .msix .cab
```

---

## Conflict Resolution

When two categories both match:
1. Check the **Priority Order** in SKILL.md Phase 2.
2. If still ambiguous, prefer the more specific category (Learning Material > Documents).
3. If truly uncertain, use Uncategorized.