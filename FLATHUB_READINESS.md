# Đánh giá mức độ sẵn sàng đưa Cursor Shuffle lên Flathub

Ngày rà soát: 2026-12-16 · Nhánh: `arena/7658c8cd-cursor-shuffle` (gốc `cf3dab3`, tag `v1.0.0`)
Phạm vi: rà soát mã nguồn + manifest + metadata so với yêu cầu Flathub và mã nguồn
`flatpak-builder-lint`, `appstream`, `flatpak`, `flatpak-builder`, `xdg-dbus-proxy`, `qtbase`.

## Trạng thái sau khi áp dụng bản sửa (cập nhật)

Các mục A1–A4, B1–B3, B5–B8, C1–C2 đã được sửa trực tiếp trong mã nguồn/nhánh này:
manifest dùng `id:`, runtime/BaseApp 6.11, `cleanup-commands`, env BaseApp, `TMPDIR=/var/tmp`,
`--talk-name=org.kde.StatusNotifierWatcher`, `python3-setuptools`, dconf module GIO
(`post-install` + `gio-querymodules`); `xcursor.py` dùng `/run/host/share/icons` và
`/run/host/user-share/icons`; backend Flatpak dùng `dconf` (không cần schema) hoặc báo
"không hỗ trợ" thay vì thất bại im lặng; autostart qua `org.freedesktop.portal.Background`
(QtDBus); hộp thoại hướng dẫn win2xcur có 6 nhóm distro (Debian/Fedora/Arch/openSUSE/Alpine/
khác), chọn binary thủ công và ghi chú Flatpak; metadata/desktop/README đã chỉnh; toàn bộ
chuỗi hiển thị đi qua `i18n.tr` (vi + en); thêm tính năng Sao lưu/Khôi phục di động
(`cursor_shuffle/backup.py`), `cursor_shuffle/distro_info.py` và workflow CI
`.github/workflows/validate.yml`.

Còn phải kiểm chứng thủ công trên máy có Flatpak (không thể chạy trong sandbox này):
`flatpak run --command=sh org.kde.Platform//6.11 -c 'which gsettings dconf; ls /usr/share/glib-2.0/schemas | grep -i desktop.interface'`
(A5), `flatpak-builder` build thật, `appstreamcli validate`, `desktop-file-validate`. C3 (lịch
sử phát triển) và C5 (Flathub AGENTS.md cấm AI tạo manifest/PR nộp app) vẫn là việc của người nộp.

## Kết luận

**Chưa sẵn sàng.** Có các lỗi chặn cứng (manifest không build được, chức năng chính có
thể không chạy trong sandbox), cộng thêm rủi ro chính sách Flathub (lịch sử phát triển
quá ngắn, thiếu bản địa hoá tiếng Anh đầy đủ) và rủi ro quy trình AI của Flathub.

## A. Lỗi chặn cứng (phải sửa trước khi nộp)

A1. **Manifest bị cắt cụt** — `flatpak/io.github.tx207.cursor-shuffle.yml` kết thúc giữa
dòng `commit: ..` (đã như vậy trong HEAD `cf3dab3`). `flatpak-builder` sẽ báo lỗi commit
không tồn tại; lint coi `git-no-commit-with-tag` là error. Cần commit thật của tag
`v1.0.0` (`cf3dab3fb621cf009a694b10e26b8bd36ab903b5`). Ngoài ra đang dùng khoá cũ
`app-id:` — dùng `id:`. File thiếu newline cuối dòng (Flathub yêu cầu có).

A2. **Chưa có bước dọn BaseApp** — thiếu `cleanup-commands` gọi script dọn của BaseApp
(`/app/cleanup-BaseApp.sh`) cùng các biến `build-options.env` mà BaseApp dùng để loại
WebEngine / numpy, và thiếu `--env=TMPDIR=/var/tmp`. Đối chiếu các manifest Flathub
PySide hiện hành (open-numismat, kcc) đều có các mục này.

A3. **Đường dẫn icon hệ thống trong sandbox sai** — `cursor_shuffle/xcursor.py:47` trả về
`/run/host/usr/share/icons` và `/run/host/usr/local/share/icons`. Flatpak thực tế bind
`/run/host/share/icons` và `/run/host/user-share/icons` (`common/flatpak-run.c:1192,1201`).
Bản thân test `tests/test_core.py::test_flatpak_theme_dirs_only_include_host_icons` đang
khẳng định đường dẫn sai này nên phải sửa cùng lúc.

A4. **`win2xcur` là phụ thuộc máy chủ** — BaseApp PySide không kèm win2xcur (và không có
Wand). Người dùng Flatpak sẽ không thể import `.cur/.ani`; nếu không chạy được thì đây là
tính năng trơ và cũng là rào cản "Host-dependent applications" của Flathub. Cần hoặc tự
viết bộ chuyển đổi trong-app (thuần Python) hoặc vô hiệu hoá tính năng Windows import
trong Flatpak kèm thông báo rõ ràng, và ghi chú trong phần mô tả cài đặt.

A5. **Không chứng minh được `gsettings` + schema `org.gnome.desktop.interface` có trong
`org.kde.Platform`** — các runtime KDE/Freedesktop không mặc định kèm schema GNOME; nếu
thiếu thì `gsettings set org.gnome.desktop.interface cursor-theme` thất bại và chức năng
cốt lõi (đổi con trỏ trên GNOME) không hoạt động. Đây là rủi ro "non-functional
submission". Phải kiểm tra thực tế ngay trên máy có Flatpak:
`flatpak run --command=sh org.kde.Platform//6.11 -c 'which gsettings; ls /usr/share/glib-2.0/schemas | grep -i desktop.interface'`.
Nếu thiếu, cần phương án khác (ví dụ chỉ dựa vào `gtk-3.0/gtk-4.0/settings.ini`, hoặc đóng
gói dconf + module GIO nhưng vẫn còn phụ thuộc schema).

## B. Lỗi chức năng / độ tin cậy trong sandbox

B1. **Ghi cấu hình dconf/GSettings** — manifest đã cấp `xdg-run/dconf`, `~/.config/dconf:rw`,
`ca.desrt.dconf` và dựng dconf 0.40, nhưng: (a) chưa chắc module `libdconfsettings.so`
được ghi đúng vào `/app/lib/gio/modules` và `gio-querymodules` được chạy; (b) chưa có
biến `DCONF_USER_CONFIG_DIR` (và cần patch như tiền lệ gnome-theme-manager nếu muốn đọc
dconf của máy chủ); (c) `GIO_EXTRA_MODULES` trong manifest thiếu dấu `/` cuối là không
sao nhưng phải khớp libdir thực tế. Nếu không dùng được thì nên bỏ hẳn dconf cho gọn.

B2. **`set_flatpak_cursor_override()`** cấp `~/.icons:ro`, `xdg-config/gtk-3.0:ro`,
`xdg-config/gtk-4.0:ro` cho ứng dụng Flatpak khác — còn thiếu `xdg-data/icons:ro` (thư mục
icon người dùng XDG mà ứng dụng ghi vào).

B3. **Các backend chỉ chạy nhờ công cụ máy chủ** (`xfconf-query`, `plasma-apply-cursortheme`,
`hyprctl`, `qdbus` tới KWin, `~/.Xresources`/`xrdb`) sẽ im lặng thất bại hoặc báo lỗi khó
hiểu trong Flatpak. Nên phát hiện `IS_FLATPAK` và trả thông báo "không hỗ trợ trong
Flatpak" thay vì thử rồi lỗi.

B4. **Idle trigger** dựa trên `xprintidle` (không có trong sandbox): UI đã tự vô hiệu hoá
với thông báo `trig_idle_unavailable` (`ui.py:2459-2464`) — chấp nhận được, chỉ cần ghi
chú trong mô tả/README.

B5. **Tray / StatusNotifier** — chính sách D-Bus mặc định chỉ cho sở hữu `$FLATPAK_ID.*` và
`org.mpris.MediaPlayer2.$FLATPAK_ID.*`; Qt tạo tên bus kiểu `org.kde.StatusNotifierItem-<pid>-<n>`
nên cần `--talk-name=org.kde.StatusNotifierWatcher` (không bị lint chặn; có tiền lệ
Vesktop/Obsidian). Thiếu thì tray ngũm, chỉ còn thông báo ở status bar.

B6. **Tự khởi động (autostart)** — `is_autostart_enabled()` luôn trả `False` trong Flatpak nên
checkbox không bao giờ phản ánh trạng thái thật; lệnh `gdbus call ... RequestBackground` cần
`gdbus` có trong runtime và commandline phải gọi được từ ngoài (`flatpak run <id>` / tên app).
Cần kiểm tra thực tế, hoặc dùng cổng `org.freedesktop.portal.Background` đúng cách (không cần
`gdbus`, có thể gọi qua QtDBus).

B7. **Khoá dự án / thời điểm** — nên dùng runtime 6.11 (PySide BaseApp cũng 6.11): 6.10 đã cũ,
Flathub yêu cầu runtime mới nhất tại thời điểm nộp và coi 6.10 có thể EOL. BaseApp 6.10 mang
PySide6 6.10.3, còn bản build local test là 6.12.1 — nên test lại trên đúng phiên bản runtime.

B8. **`setuptools` không có trong danh sách requirements của PySide BaseApp 6.10** (chỉ có
PyOpenGL, build, distro, numpy, packaging, patchelf, pyproject_hooks). Cần thêm module
`python3-setuptools` hoặc dùng `python3-requirements.json` riêng.

B9. **Biến môi trường `XDG_DATA_HOME` / `XDG_CONFIG_HOME`** — Flatpak ghi đè thành
`~/.var/app/<id>/data|config`; trong khi người dùng đặt `XDG_DATA_HOME` tuỳ biến thì đường
dẫn `~/.local/share/icons` không còn khớp với thư mục host được cấp quyền. Nên dùng
`HOST_XDG_DATA_HOME` nếu có. (Trường hợp mặc định hiện vẫn chạy nhờ quyền
`xdg-data/icons:create` và cơ chế bind thư mục con của Flatpak.)

## C. Metadata, đóng gói, chính sách

C1. **AppStream** — `summary` 69 ký tự ✓, đoạn mô tả đầu 258 ký tự ✓, `developer id` ✓,
`content_rating` ✓, release có ngày ✓. Còn:
   - Mô tả nhắc `x.com/BLZ_pixel` và `pixiv.net/users/5180178` dạng văn bản thuần (không có
     `https://` nên hiện không kích hoạt cảnh báo `description-has-plaintext-url`, nhưng nên
     chuyển thành thẻ `<url>` hoặc bỏ đi cho an toàn và nhất quán).
   - Mô tả quảng cáo tính năng import Windows qua win2xcur trong khi Flatpak không có công cụ
     này — xung đột với A4.
   - Screenshot đang trỏ `raw.githubusercontent.com/.../main/...` — nên ghim theo tag để tránh
     vỡ ảnh khi `main` đổi.
   - Thiếu dòng trống cuối file; desktop file cũng thiếu.
   - `Categories` desktop (`Settings;DesktopSettings;`) lệch với metainfo (`Settings;Utility`).
   - Nên chạy `appstreamcli validate --no-net` và `desktop-file-validate` trong CI (hiện chỉ
     có workflow build AppImage).

C2. **Bản địa hoá** — Flathub yêu cầu bản địa hoá tiếng Anh đầy đủ cho giao diện, nội dung,
desktop file, metainfo và tài liệu. Đang có nhiều chuỗi tiếng Việt hardcode trong
`platform_backend.py`, `archive_safe.py`, `windows_cursor.py` — cần đưa qua `i18n.tr()` hoặc
viết tiếng Anh, hoặc khai báo trong mô tả rằng ứng dụng không chỉ có tiếng Anh.

C3. **Lịch sử phát triển** — repo tạo 2026-12-15, 17 commit, 1 release. Chính sách
"Insufficient development history": dự án mới tồn tại rất ngắn thường bị từ chối/hoãn
(tuỳ nghiên cứu từng trường hợp). Đây là rủi ro chính sách lớn, không sửa bằng code được.

C4. **Giấy phép** — GPL-3.0-only + CC0-1.0 ✓; `LICENSE` nằm ở gốc nên flatpak-builder tự cài
vào `share/licenses/$FLATPAK_ID`; module dconf cũng cần giấy phép đi kèm (script tự động).

C5. **Quy trình AI của Flathub** — `flathub/flathub/AGENTS.md` cấm: (a) tạo/sửa manifest
Flatpak bằng AI, (b) mở/tự động hoá PR nộp app hoặc viết commit message/mô tả/bình luận,
(c) AI review. Người nộp phải tự viết manifest và tự tạo PR; đồng thời phải công khai phần
nào trong ứng dụng/đóng gói do AI sinh, và PR phải mở vào nhánh `new-pr`.

## D. Điểm đã tốt

- App-ID `io.github.tx207.cursor-shuffle` hợp lệ, khớp tên file manifest/metainfo/desktop/icon,
  trỏ đúng repo `https://github.com/tx207/cursor-shuffle` (truy cập được).
- `command`/`Exec`/`Icon` nhất quán; icon SVG đặt tên theo app-id; giấy phép GPL-3.0-only + CC0 ✓.
- Có xử lý `IS_FLATPAK` (ẩn nút tạo launcher, hiện trạng thái sandbox, thoát idle trigger an toàn).
- Cấu hình lưu trong `$XDG_CONFIG_HOME`; không telemetry; mở URL qua `QUrl.openUrl` (ra portal);
  không ghi mạng khác; giải nén archive đã kiểm tra path traversal/symlink; 65 test pass.
- Không xin quyền mạng (`--share=network` không có), quyền sandbox tương đối gọn.

## E. Thứ tự khắc phục đề xuất

1. Sửa manifest: commit thật cho tag v1.0.0, `id:`, đủ newline, cleanup-commands/BaseApp,
   `TMPDIR=/var/tmp`, `--talk-name=org.kde.StatusNotifierWatcher`, runtime/BaseApp 6.11,
   `python3-setuptools`, rà lại dconf hoặc bỏ.
2. Sửa `xcursor.py` + test (A3); thêm `HOST_XDG_DATA_HOME` (B9); thêm `xdg-data/icons:ro` (B2).
3. Xử lý win2xcur trong Flatpak (A4) và kiểm chứng gsettings/schema (A5) trên runtime thật.
4. Chống thất bại cho backend KDE/XFCE/Hyprland/Xresources (B3); kiểm tra autostart (B6).
5. Sửa metadata (C1) và bản địa hoá tiếng Anh (C2).
6. Thêm `appstreamcli validate --no-net`, `desktop-file-validate`, `flatpak-builder-lint` vào CI.
7. Tự viết manifest bản cuối, tự mở PR vào `new-pr` (C5), khai báo phần do AI sinh.
