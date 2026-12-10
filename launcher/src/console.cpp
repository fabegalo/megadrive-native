// Mega Drive / Genesis, 32X and Mega-CD, driven through scripts/megadrive.py
// prepare|play. Cartridges need no firmware; 32X needs its three boot ROMs from
// one folder and Mega-CD discs boot through the user's NTSC-U BIOS.
#include "console.hpp"

#include <QDir>
#include <QFileInfo>
#include <QRegularExpression>

namespace nl::console {
namespace {
const QString kBios = QStringLiteral("mega-cd-bios");
const QStringList k32xRoles = {QStringLiteral("32x-vector"), QStringLiteral("32x-master"), QStringLiteral("32x-slave")};

// Firmware is optional until the library holds a game of the system that needs it.
bool has_system(const QVector<Entry>& entries, const QString& system) {
    for (const auto& e : entries)
        if (e.kind == QLatin1String("game") && e.system == system) return true;
    return false;
}

int count_role(const QVector<Entry>& entries, const QStringList& roles) {
    int count = 0;
    for (const auto& e : entries) count += e.kind == QLatin1String("firmware") && roles.contains(e.role);
    return count;
}

// The CLI reads the three 32X boot ROMs from one folder; returns it, or why not.
QString folder_32x(const QVector<Entry>& entries, const QVariantMap& active, QString* error) {
    QString folder;
    for (const auto& role : k32xRoles) {
        const Entry* e = active_firmware(entries, active, role);
        if (!e) {
            *error = QStringLiteral("Add the three 32X boot ROMs on the BIOS page first");
            return {};
        }
        const QString dir = QFileInfo(e->path).absolutePath();
        if (!folder.isEmpty() && dir != folder) {
            *error = QStringLiteral("Keep the three 32X boot ROMs together in one folder");
            return {};
        }
        folder = dir;
    }
    return folder;
}
} // namespace

namespace {
struct Binding { const char* button; int vk; };
// Same defaults as the native machine (src/host.hpp).
constexpr Binding kKeys[] = {{"Up", 0x26}, {"Down", 0x28}, {"Left", 0x25}, {"Right", 0x27}, {"A", 'Z'}, {"B", 'X'}, {"C", 'C'},
                             {"Start", 0x0d}, {"X", 'A'}, {"Y", 'S'}, {"Z", 'D'}, {"Mode", 0x10}, {"Reset", 0x70}};
const std::pair<int, int> kQtKeys[] = {{Qt::Key_Up, 0x26},     {Qt::Key_Down, 0x28},    {Qt::Key_Left, 0x25},  {Qt::Key_Right, 0x27},
                                       {Qt::Key_Return, 0x0d}, {Qt::Key_Enter, 0x0d},   {Qt::Key_Space, 0x20}, {Qt::Key_Tab, 0x09},
                                       {Qt::Key_Backspace, 0x08}, {Qt::Key_Shift, 0x10}, {Qt::Key_Control, 0x11}, {Qt::Key_Alt, 0x12}};
void control_args(const QJsonObject& settings, QStringList* args) {
    const auto controls = settings.value(QStringLiteral("controls")).toObject();
    const QString pad = controls.value(QStringLiteral("pad")).toString(QStringLiteral("auto"));
    if (pad == QLatin1String("3") || pad == QLatin1String("6")) *args << QStringLiteral("--pad") << pad;
    QStringList keys;
    for (const auto& b : key_bindings(settings)) {
        const auto m = b.toMap();
        keys << QStringLiteral("%1=%2").arg(m.value(QStringLiteral("button")).toString()).arg(m.value(QStringLiteral("vk")).toInt());
    }
    if (controls.contains(QStringLiteral("keys"))) *args << QStringLiteral("--keymap") << keys.join(QLatin1Char(','));
}
} // namespace

QVariantList key_bindings(const QJsonObject& settings) {
    const auto saved = settings.value(QStringLiteral("controls")).toObject().value(QStringLiteral("keys")).toObject();
    QVariantList list;
    for (const auto& k : kKeys) {
        const int vk = saved.value(QLatin1String(k.button)).toInt(k.vk);
        list << QVariantMap{{QStringLiteral("button"), QLatin1String(k.button)}, {QStringLiteral("vk"), vk}, {QStringLiteral("name"), key_name(vk)}};
    }
    return list;
}

int qt_key_to_vk(int qt_key) {
    if ((qt_key >= Qt::Key_A && qt_key <= Qt::Key_Z) || (qt_key >= Qt::Key_0 && qt_key <= Qt::Key_9)) return qt_key; // same codes
    if (qt_key >= Qt::Key_F1 && qt_key <= Qt::Key_F12) return 0x70 + (qt_key - Qt::Key_F1);
    for (const auto& [qt, vk] : kQtKeys)
        if (qt == qt_key) return vk;
    return 0;
}

QString key_name(int vk) {
    if ((vk >= 'A' && vk <= 'Z') || (vk >= '0' && vk <= '9')) return QString(QChar(vk));
    if (vk >= 0x70 && vk <= 0x7b) return QStringLiteral("F%1").arg(vk - 0x6f);
    switch (vk) {
    case 0x26: return QStringLiteral("↑");
    case 0x28: return QStringLiteral("↓");
    case 0x25: return QStringLiteral("←");
    case 0x27: return QStringLiteral("→");
    case 0x0d: return QStringLiteral("Enter");
    case 0x20: return QStringLiteral("Space");
    case 0x09: return QStringLiteral("Tab");
    case 0x08: return QStringLiteral("Backspace");
    case 0x10: return QStringLiteral("Shift");
    case 0x11: return QStringLiteral("Ctrl");
    case 0x12: return QStringLiteral("Alt");
    }
    return QStringLiteral("#%1").arg(vk);
}

QString mega_cd_profile(const Entry& bios) {
    // Model 2 units ship the "CD2 BOOT ROM"; the CLI verifies the full header again.
    const QString model = bios.headerTitle.startsWith(QLatin1String("CD2 BOOT ROM")) ? QStringLiteral("mega-cd2-")
                                                                                     : QStringLiteral("mega-cd-");
    if (bios.region == QLatin1String("NTSC-U")) return model + QStringLiteral("ntsc-u");
    if (bios.region == QLatin1String("NTSC-J")) return model + QStringLiteral("ntsc-j");
    if (bios.region == QLatin1String("PAL")) return model + QStringLiteral("pal");
    return {};
}

QVariantMap brand() {
    return {{QStringLiteral("id"), QStringLiteral("megadrive")},
            {QStringLiteral("name"), QStringLiteral("megadrive-native")},
            {QStringLiteral("system"), QStringLiteral("Mega Drive / Genesis · 32X · Mega-CD")},
            {QStringLiteral("tagline"), QStringLiteral("Original Mega Drive software, offline native execution.")},
            {QStringLiteral("firmwarePage"), QStringLiteral("BIOS")},
            {QStringLiteral("contentWord"), QStringLiteral("games")},
            {QStringLiteral("emptyHint"),
             QStringLiteral("Add raw .md / .bin / .32x cartridge dumps or .cue discs you own, or a folder of them. "
                            "Drag and drop works too.")},
            {QStringLiteral("searchHint"), QStringLiteral("Search title or header")},
            {QStringLiteral("repository"), QStringLiteral("https://github.com/fabegalo/megadrive-native")},
            {QStringLiteral("bannerAspect"), 4.4},
            {QStringLiteral("gameFolder"), QStringLiteral("content/roms/mega-drive")},
            {QStringLiteral("evidence"), QStringLiteral("docs/architecture.md")},
            {QStringLiteral("usesBuildDir"), true},
            {QStringLiteral("cpu"), QStringLiteral("68000 · Z80 · SH-2")}};
}

QStringList scan_suffixes() {
    return {QStringLiteral("md"), QStringLiteral("gen"), QStringLiteral("bin"), QStringLiteral("32x"), QStringLiteral("cue")};
}
QStringList default_folders() { return {QStringLiteral("content/roms"), QStringLiteral("content/discs"), QStringLiteral("content/bios")}; }
// A configured build directory's cache names its compiler and Ninja; the CLI configures
// a new one (a release package's first preparation) with Ninja and Clang from PATH.
QStringList build_tools(bool configured) {
    if (configured) return {QStringLiteral("cmake")};
#ifdef Q_OS_WIN
    return {QStringLiteral("cmake"), QStringLiteral("ninja"), QStringLiteral("clang-cl")};
#else
    return {QStringLiteral("cmake"), QStringLiteral("ninja"), QStringLiteral("clang++")};
#endif
}
QStringList file_filters() {
    return {QStringLiteral("Mega Drive, 32X and Mega-CD (*.md *.gen *.bin *.32x *.cue)"), QStringLiteral("All files (*)")};
}

// Without a choice, prefer verified dumps over ones tagged bad, hacked or overdumped.
static int dump_rank(const QString& path) {
    const QString name = QFileInfo(path).fileName().toLower();
    if (name.contains(QLatin1String("[!]"))) return 0;
    return name.contains(QLatin1Char('[')) || name.contains(QLatin1String("non-working")) ? 2 : 1;
}

// The Sega CD Model 1 boot ROM is the qualified Mega-CD BIOS; its newer revision first.
static bool preferred(const Entry& a, const Entry& b) {
    const bool sega_a = a.headerTitle.startsWith(QLatin1String("SEGA-CD BOOT ROM"));
    const bool sega_b = b.headerTitle.startsWith(QLatin1String("SEGA-CD BOOT ROM"));
    if (sega_a != sega_b) return sega_a;
    if (dump_rank(a.path) != dump_rank(b.path)) return dump_rank(a.path) < dump_rank(b.path);
    if (a.headerTitle != b.headerTitle) return a.headerTitle > b.headerTitle;
    return a.path < b.path;
}

const Entry* active_firmware(const QVector<Entry>& entries, const QVariantMap& active, const QString& role) {
    const QString chosen = active.value(role).toString();
    const Entry* first = nullptr;
    for (const auto& e : entries) {
        if (e.kind != QLatin1String("firmware") || e.role != role || !e.ready()) continue;
        if (e.id == chosen) return &e;
        if (!first || preferred(e, *first)) first = &e;
    }
    return first;
}

QVariantList firmware_slots(const QVector<Entry>& entries, const QVariantMap& active, const QString& root) {
    const Entry* bios = active_firmware(entries, active, kBios);
    QString error;
    const QString folder = folder_32x(entries, active, &error);
    QStringList ids;
    for (const auto& role : k32xRoles)
        if (const Entry* e = active_firmware(entries, active, role)) ids << e->id;
    return {
        QVariantMap{
            {QStringLiteral("role"), kBios},
            {QStringLiteral("title"), QStringLiteral("Mega-CD BIOS")},
            {QStringLiteral("icon"), QStringLiteral("disc")},
            {QStringLiteral("description"),
             QStringLiteral("The Mega-CD system ROM that boots every disc. Model 1 USA, Japan and Europe BIOS select "
                            "their own console region; discs must match it. Model 2 and other revisions are listed but not used.")},
            {QStringLiteral("expected"), QStringLiteral("128 KiB, Model 1")},
            {QStringLiteral("requiredFor"), QStringLiteral("Mega-CD discs")},
            {QStringLiteral("folder"), QDir::toNativeSeparators(QDir(root).filePath(QStringLiteral("content/bios/mega-cd")))},
            {QStringLiteral("ready"), bios != nullptr},
            {QStringLiteral("optional"), !has_system(entries, QStringLiteral("mega-cd"))},
            {QStringLiteral("activeId"), bios ? bios->id : QString()},
            {QStringLiteral("activePath"), bios ? QDir::toNativeSeparators(bios->path) : QString()},
            {QStringLiteral("count"), count_role(entries, {kBios})},
        },
        QVariantMap{
            {QStringLiteral("role"), k32xRoles.first()},
            {QStringLiteral("roles"), k32xRoles},
            {QStringLiteral("title"), QStringLiteral("32X boot ROMs")},
            {QStringLiteral("icon"), QStringLiteral("cpu")},
            {QStringLiteral("description"),
             QStringLiteral("The 32X 68000 vector ROM and the master and slave SH-2 boot ROMs. The CLI reads all three "
                            "from one folder, so keep them together.")},
            {QStringLiteral("expected"), QStringLiteral("256 bytes + 2 KiB + 1 KiB")},
            {QStringLiteral("requiredFor"), QStringLiteral("32X cartridges")},
            {QStringLiteral("folder"), QDir::toNativeSeparators(QDir(root).filePath(QStringLiteral("content/bios/32x")))},
            {QStringLiteral("ready"), !folder.isEmpty()},
            {QStringLiteral("optional"), !has_system(entries, QStringLiteral("32x"))},
            {QStringLiteral("activeIds"), ids},
            {QStringLiteral("activePath"), QDir::toNativeSeparators(folder)},
            {QStringLiteral("count"), count_role(entries, k32xRoles)},
        }};
}

Command command(const Entry& entry, const QString& mode, const QVector<Entry>& entries, const QVariantMap& active,
                const QJsonObject& settings, const QString& root) {
    if (entry.kind != QLatin1String("game") || !entry.ready()) return {{}, QStringLiteral("This game cannot be prepared")};
    QStringList args{QDir(root).filePath(QStringLiteral("scripts/megadrive.py")), mode};
    if (entry.system == QLatin1String("mega-cd")) {
        const Entry* bios = active_firmware(entries, active, kBios);
        if (!bios) return {{}, QStringLiteral("Add a Mega-CD BIOS on the BIOS page first")};
        // The console's region is the BIOS's own; the original BIOS also refuses other regions' discs.
        const QString profile = mega_cd_profile(*bios);
        if (profile.isEmpty()) return {{}, QStringLiteral("The selected Mega-CD BIOS has no qualified region profile")};
        if (!entry.region.isEmpty() && entry.region != bios->region)
            return {{}, QStringLiteral("Select a Mega-CD BIOS of this disc's region on the BIOS page")};
        args << bios->path << QStringLiteral("--profile") << profile << QStringLiteral("--disc") << entry.path;
    } else if (entry.system == QLatin1String("32x")) {
        QString error;
        const QString folder = folder_32x(entries, active, &error);
        if (folder.isEmpty()) return {{}, error};
        args << entry.path << QStringLiteral("--profile") << QStringLiteral("32x-ntsc-u") << QStringLiteral("--firmware-dir") << folder;
    } else {
        // The cartridge's first header region (USA, then Japan, then Europe) selects the console.
        args << entry.path << QStringLiteral("--profile")
             << (entry.region == QLatin1String("NTSC-J") ? QStringLiteral("md-ntsc-j-no-tmss")
                 : entry.region == QLatin1String("PAL")  ? QStringLiteral("md-pal-no-tmss")
                                                         : QStringLiteral("md-ntsc-u-no-tmss"));
    }
    if (mode == QLatin1String("play")) control_args(settings, &args);
    // Without a choice the CLI uses (and configures on first use) its own build folder.
    const QString build = settings.value(QStringLiteral("buildDir")).toString();
    if (!build.isEmpty()) args << QStringLiteral("--build") << build;
    return {args, {}};
}

QString initial_stage(const QString& mode) {
    Q_UNUSED(mode)
    return QStringLiteral("Building the code generator");
}

// The CLI echoes each step as "+ <command>"; Ninja prints [n/m] while compiling.
QString stage(const QString& line, const QString& mode) {
    if (line.startsWith(QLatin1String("Prepared:")))
        return mode == QLatin1String("play") ? QStringLiteral("Running") : QStringLiteral("Prepared");
    if (!line.startsWith(QLatin1String("+ "))) return {};
    if (line.contains(QLatin1String("--target mdn-codegen"))) return QStringLiteral("Building the code generator");
    if (line.contains(QLatin1String("z80_codegen.py"))) return QStringLiteral("Translating Z80 code");
    if (line.contains(QLatin1String("sh2_codegen.py"))) return QStringLiteral("Translating SH-2 code");
    if (line.contains(QLatin1String("-DMDN_PREPARED"))) return QStringLiteral("Configuring the native machine");
    if (line.contains(QLatin1String("--target mdn-machine"))) return QStringLiteral("Compiling the native machine");
    if (line.contains(QLatin1String("mdn-codegen"))) return QStringLiteral("Translating 68000 code");
    return {};
}

bool host_supported() {
#if defined(Q_OS_WIN)
    return true;
#else
    return false;
#endif
}
} // namespace nl::console
