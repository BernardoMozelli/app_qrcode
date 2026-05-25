<?php
/**
 * Descriptografia compatível com o app Python
 * 
 * URL gerada pelo QR Code:
 *   https://seusite.com/info-carteirinha/?token=ABEiM0RV...
 *
 * PHP recebe via $_GET['token'] — já decodificado pelo servidor (URL decode automático)
 */

function descriptografar_carteirinha($token, $senha) {
    // Base64 padrão — sem strtr necessário, pois o Python envia padrão + URL-encoded
    $raw = base64_decode($token);
    if ($raw === false || strlen($raw) < 16) {
        return false;
    }
    $iv      = substr($raw, 0, 16);
    $cifrado = substr($raw, 16);
    $chave   = hash('sha256', $senha, true);

    $dados = openssl_decrypt(
        $cifrado,
        'AES-256-CBC',
        $chave,
        OPENSSL_RAW_DATA,
        $iv
    );

    return $dados; // "Nome|Matricula|Secretaria"
}

// ── Uso ───────────────────────────────────────────────────────────────────────
$senha = 'sua_senha_secreta_aqui_minimo_32_caracteres'; // mesma do config.json
$token = $_GET['token'] ?? '';

if (empty($token)) {
    http_response_code(400);
    echo json_encode(['erro' => 'Token ausente']);
    exit;
}

$dados = descriptografar_carteirinha($token, $senha);

if ($dados === false) {
    http_response_code(401);
    echo json_encode(['erro' => 'Token inválido']);
    exit;
}

$partes = explode('|', $dados);
$nome       = $partes[0] ?? '';
$matricula  = $partes[1] ?? '';
$secretaria = $partes[2] ?? '';

// Retornar os dados (adapte para seu template WordPress)
echo json_encode([
    'nome'       => $nome,
    'matricula'  => $matricula,
    'secretaria' => $secretaria,
    'valido'     => true,
]);
