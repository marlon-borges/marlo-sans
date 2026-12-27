# Marlo Sans

Família sem serifa para interfaces, com português completo, seis pesos, itálicos e versão variável.
É derivada da [Asta Sans](https://github.com/42dot/Asta-Sans), da 42dot, e não tem vínculo com ela.

## Arquivos

| Pasta | Conteúdo | Uso |
|---|---|---|
| `fonts/web` | 2 variáveis em `.woff2`, só latim e símbolos | sites e sistemas |
| `fonts/variable` | 2 variáveis completas, com coreano | Figma e programas de design |
| `fonts/ttf` | 12 arquivos, um por peso e estilo | programas sem suporte a variáveis |

Instale as variáveis ou os TTFs de cada peso, não os dois: eles têm o mesmo nome de família.

## Uso na web

```css
@font-face {
  font-family: "Marlo Sans";
  src: url("MarloSans[wght].woff2") format("woff2");
  font-weight: 300 800;
  font-display: swap;
}
@font-face {
  font-family: "Marlo Sans";
  src: url("MarloSans-Italic[wght].woff2") format("woff2");
  font-weight: 300 800;
  font-style: italic;
  font-display: swap;
}

body { font-family: "Marlo Sans", system-ui, sans-serif; }
.tabela { font-feature-settings: "tnum"; }          /* números de largura fixa */
.codigo { font-feature-settings: "ss02", "ss04", "zero"; }
```

## Alternativas

| Feature | O que muda |
|---|---|
| `ss01` | 3, 6 e 9 alternativos |
| `ss02` | I maiúsculo sem serifas |
| `ss03` | "a" sem a perninha |
| `ss04` | "l" com perna reta |
| `zero` | zero cortado |
| `tnum` | números de largura fixa, para tabelas |

## O que muda em relação à Asta Sans

- Letras acentuadas do português e `ª º § ¡ ¿ ´ ¨ ¸ Ø ø ⌀ ≈ µ Δ π`
- Itálicos de 9° em todos os caracteres
- Medium com a espessura que a Asta tem no peso 540
- Til e crase combinantes redesenhados; expoentes e `°` um pouco mais cheios
- `: ; … • ·` e aspas alinhados às letras latinas; aspas de abrir, de fechar e retas agora são diferentes
- Tudo 5% maior por igual: 14 px na Marlo Sans equivalem a 14 px na Geist
- Número 1 com menos espaço à direita; em `tnum` ele não muda
- `(c)`, `--` e `,.` não são mais trocados automaticamente por outros sinais

## Compilar

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python sources/build.py
```

A primeira compilação leva alguns minutos, porque converte as fontes originais. Para desenhar, use
`sources/build.py --rapido`, que ignora o coreano e grava em `build/`. As checagens de `sources/check.py`
rodam no fim e interrompem a compilação se algo sair errado.

## Testar sem instalar

```bash
python3 -m http.server 8042
```

Abra `http://localhost:8042/proof/` (ou `/proof/?rapido` para ver a compilação rápida).

## Licença

[SIL Open Font License 1.1](OFL.txt). A Asta Sans é de 42dot, Chang Song, Jihyun Ha e Beumky Hong.
