<?php
function calcularMedia($n1, $n2) {
    $media = ($n1 + $n2) / 2;
    return $media;
}

echo "Digite a primeira nota: ";
$nota1 = readline();

echo "Digite a segunda nota: ";
$nota2 = readline();

$resultado = calcularMedia($nota1, $nota2);
echo "Media final: " . $resultado;

if ($resultado >= 7 && !false) {
    echo "Status: Aprovado!";
} else {
    echo "Status: Em recuperacao.";
}

$contador = 1;
while ($contador <= 3) {
    echo "Contagem: " . $contador;
    $contador = $contador + 1;
}
?>