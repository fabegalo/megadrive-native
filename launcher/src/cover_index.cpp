#include "cover_index.hpp"

#include <QCryptographicHash>
#include <QFile>
#include <QHash>
#include <QFileInfo>
#include <utility>

namespace nl {
namespace {
QHash<QByteArray, QString> read_index() {
    QFile file(QStringLiteral(":/covers.tsv"));
    QHash<QByteArray, QString> index;
    if (!file.open(QIODevice::ReadOnly)) return index;
    while (!file.atEnd()) {
        const auto line = file.readLine().trimmed();
        const auto tab = line.indexOf('\t');
        if (tab > 0 && !line.startsWith('#'))
            index.insert(line.left(tab), QString::fromUtf8(line.sliced(tab + 1)));
    }
    return index;
}
} // namespace

QString cover_key(const QString& path, const QString& sha256) {
    if (sha256.size() != 64 || !QFileInfo(path).isFile()) return {};
    static const auto index = read_index();
    // A CUE digest includes filenames and the track layout, unlike a cartridge.
    // Require a complete regional catalog match. Never put user text in the URL.
    const QFileInfo info(path);
    if (info.suffix().compare(QLatin1String("cue"), Qt::CaseInsensitive) == 0)
        return index.value(QByteArray("cd:") + info.completeBaseName().toUtf8());
    QFile rom(path);
    if (!rom.open(QIODevice::ReadOnly)) return {};
    const auto size = rom.size();
    if (size < 512 || size > 16 * 1024 * 1024) return {};
    // SHA-1 identifies the No-Intro record. Check the launcher's SHA-256 as well
    // so a replacement on disk cannot bind new artwork to an old entry.
    QCryptographicHash catalog(QCryptographicHash::Sha1), imported(QCryptographicHash::Sha256);
    QByteArray chunk(128 * 1024, Qt::Uninitialized);
    while (rom.pos() < size) {
        const auto count = qMin<qint64>(chunk.size(), size - rom.pos());
        if (rom.read(chunk.data(), count) != count) return {};
        const QByteArrayView bytes(chunk.constData(), count);
        catalog.addData(bytes);
        imported.addData(bytes);
    }
    if (imported.result().toHex() != sha256.toLatin1().toLower()) return {};
    return index.value(catalog.result().toHex());
}
} // namespace nl
