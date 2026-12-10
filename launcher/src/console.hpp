#pragma once
// What differs between consoles: content, firmware roles and how the project's
// CLI is invoked. Everything else in the launcher is console-neutral.
#include "entry.hpp"

#include <QJsonObject>
#include <QStringList>
#include <QVariantList>
#include <QVariantMap>
#include <QVector>

namespace nl::console {
QVariantMap brand();
QString mega_cd_profile(const Entry& bios); // BIOS model and header region -> CLI profile, or empty
// Controller 1 keyboard bindings (settings "controls.keys", Windows virtual-key codes):
// [{button, vk, name}] in the machine's input order, defaults where unset.
QVariantList key_bindings(const QJsonObject& settings);
int qt_key_to_vk(int qt_key); // 0 when the key cannot be bound
QString key_name(int vk);
QStringList scan_suffixes();   // lower case, without the dot
QStringList default_folders(); // relative to the project root, scanned when present
// Executables preparation needs on PATH; an unconfigured build folder also needs Ninja and Clang.
QStringList build_tools(bool configured);
QStringList file_filters();    // file dialog filters (English; the UI translates them)

// Firmware the user selected for a role, or the first ready one.
const Entry* active_firmware(const QVector<Entry>& entries, const QVariantMap& active, const QString& role);
QVariantList firmware_slots(const QVector<Entry>& entries, const QVariantMap& active, const QString& root);

struct Command {
    QStringList arguments; // after the Python interpreter
    QString error;         // why the entry cannot be prepared or started (English)
};
// mode: "prepare" or "play".
Command command(const Entry& entry, const QString& mode, const QVector<Entry>& entries, const QVariantMap& active,
                const QJsonObject& settings, const QString& root);
// Progress label for one line of CLI output, or empty to keep the current one.
QString stage(const QString& line, const QString& mode);
QString initial_stage(const QString& mode);
// Native sessions need a host adapter; the CLI implements Windows x64 first.
bool host_supported();
} // namespace nl::console
