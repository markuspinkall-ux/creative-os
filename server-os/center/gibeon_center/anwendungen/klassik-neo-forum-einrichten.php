<?php
declare(strict_types=1);
/*
 * Richtet das Klassik Neo Forum ohne Browser ein – macht dasselbe wie dessen install.php:
 * Tabellen anlegen, Forenname setzen, Administrator anlegen, config.php schreiben.
 *
 * Aufruf (vom Gibeon Server Center):  php klassik-neo-forum-einrichten.php <Forenordner>
 * Die Angaben kommen als JSON über die Standardeingabe (Passwörter stehen so nie in der Prozessliste):
 *   {"db": {"name", "user", "pass"}, "forum": "Name", "admin": {"name", "email", "pass"}}
 */

function fehler(string $text): void
{
    fwrite(STDERR, $text . "\n");
    exit(1);
}

$ordner = $argv[1] ?? '';
if ($ordner === '' || !is_file($ordner . '/install/schema.sql')) {
    fehler('Forenordner ohne install/schema.sql: ' . $ordner);
}
if (is_file($ordner . '/config.php')) {
    fehler('Das Forum ist dort schon eingerichtet (config.php vorhanden).');
}
$d = json_decode((string)stream_get_contents(STDIN), true);
if (!is_array($d)) {
    fehler('Ungültige Angaben.');
}
$db = $d['db'] ?? [];
$admin = $d['admin'] ?? [];
$forum = trim((string)($d['forum'] ?? '')) ?: 'Community';

try {
    $pdo = new PDO(sprintf('mysql:host=localhost;dbname=%s;charset=utf8mb4', $db['name']), $db['user'], $db['pass'],
        [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
    if ($pdo->query("SHOW TABLES LIKE 'users'")->fetchColumn()) {
        fehler('Die Datenbank ist nicht leer.');
    }
    $sql = (string)file_get_contents($ordner . '/install/schema.sql');
    $sql = preg_replace('/^--.*$/m', '', $sql);
    foreach (preg_split('/;\s*\n/', $sql) as $stmt) {
        if (trim($stmt) !== '') {
            $pdo->exec($stmt);
        }
    }
    $pdo->prepare('UPDATE settings SET value = ? WHERE name = ?')->execute([$forum, 'board_name']);
    $pdo->prepare('INSERT INTO users (username, email, password_hash, group_id, status) VALUES (?, ?, ?, 1, "active")')
        ->execute([$admin['name'], $admin['email'], password_hash((string)$admin['pass'], PASSWORD_DEFAULT)]);
} catch (Throwable $e) {
    fehler('Datenbankfehler: ' . $e->getMessage());
}

$config = "<?php\n// Vom Gibeon Server Center eingerichtet am " . date('d.m.Y H:i') . "\nreturn " . var_export([
    'db' => ['host' => 'localhost', 'port' => 3306, 'name' => $db['name'], 'user' => $db['user'], 'pass' => $db['pass']],
    'timezone' => 'Europe/Berlin',
    'mail_from' => null,
], true) . ";\n";
if (file_put_contents($ordner . '/config.php', $config, LOCK_EX) === false) {
    fehler('config.php konnte nicht geschrieben werden.');
}
echo "Forum eingerichtet: Tabellen angelegt, Administrator „{$admin['name']}“ erstellt.\n";
