[English](README.md) | **Português**

# Marlo Sans

Família sem serifa para interfaces, com português completo, seis pesos, itálicos e versão variável.
É derivada da [Asta Sans](https://github.com/42dot/Asta-Sans), da 42dot, e não tem vínculo com ela.

![Marlo Sans, uma sem serifa para interfaces e títulos](docs/images/cover.png)
![Letras, números, acentos, pontuação e símbolos](docs/images/glyphs.png)
![Marlo Sans ao lado da Marlo Sans Display, com os seis pesos](docs/images/cuts.png)
![Cartões, menu, formulário, gráfico e botões com a Marlo Sans](docs/images/ui.png)
![Recursos OpenType desligados e ligados](docs/images/features.png)

## Arquivos

Baixe o zip da [última release](https://github.com/marlon-borges/marlo-sans/releases/latest) ou use as pastas abaixo.

| Pasta | Conteúdo | Uso |
|---|---|---|
| `fonts/web` | 2 variáveis em `.woff2`, só latim e símbolos | sites e sistemas |
| `fonts/variable` | 2 variáveis completas, com coreano | Figma e programas de design |
| `fonts/ttf` | 12 arquivos, um por peso e estilo | programas sem suporte a variáveis |
| `fonts/display` | a família Marlo Sans Display, com as mesmas três pastas, sem coreano | títulos |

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

## Marlo Sans Display

Para títulos a partir de uns 24 px. Em texto menor use a Marlo Sans, que tem espaços mais abertos e separa melhor
as palavras. Em relação a ela, a Display:

- tem espaços de 3% a 6% mais justos e traço um pouco mais fino no Regular e no Medium
- usa por padrão "a" e "u" sem perninha, "f" e "t" mais curtos, 3, 6 e 9 alternativos, 1 curvo e pontos redondos
- traz as formas de texto de volta em `ss01` (3 6 9), `ss03` (a), `ss05` (u), `ss06` (f, t), `ss09`
  (pontos quadrados) e `ss10` (1 reto)

```css
@font-face {
  font-family: "Marlo Sans Display";
  src: url("MarloSansDisplay[wght].woff2") format("woff2");
  font-weight: 300 800;
  font-display: swap;
}

h1, h2 { font-family: "Marlo Sans Display", "Marlo Sans", system-ui, sans-serif; }
```

## Alternativas da Marlo Sans

| Feature | O que muda |
|---|---|
| `liga` | junta `tt ff fi fl` e transforma `->` `-->` `--->` `<-` `<->` `=>` `!=` em sinais; vem ligado |
| `ss01` | 3, 6 e 9 alternativos |
| `ss02` | I maiúsculo com serifas, para diferenciar do l e do 1 |
| `ss03` | "a" sem a perninha |
| `ss04` | "l" com perna reta |
| `ss07` | R com a perna curva |
| `ss08` | G com haste na direita |
| `ss09` | pontos redondos no i, no j, no trema e na pontuação |
| `ss10` | 1 com a bandeira curva |
| `case` | sobe `: - – — ( ) [ ] { } « » • · ¡ ¿ @`, setas e sinais de conta para o meio das maiúsculas e dos números: `10:30`, `(A-B)` |
| `zero` | zero cortado |
| `tnum` | números de largura fixa, para tabelas |
| `frac` | frações |

`liga`, `ss02`, `ss04`, `ss07`, `ss08`, `case`, `zero`, `tnum` e `frac` funcionam igual na Marlo Sans Display. No Figma, `liga` é o botão
Ligatures das opções de texto. Na web, desligue com `font-variant-ligatures: none`; os navegadores também desligam
sozinhos em textos com `letter-spacing`.

## O que muda em relação à Asta Sans

- I maiúsculo sem serifas; o original está em `ss02`
- Letras acentuadas do português e `ª º § ¡ ¿ ´ ¨ ¸ Ø ø ⌀ ≈ µ Δ π`
- Itálicos de 9° em todos os caracteres
- Medium com a espessura que a Asta tem no peso 540
- Til e crase combinantes redesenhados; expoentes e `°` um pouco mais cheios
- `: ; … • ·` e aspas alinhados às letras latinas; aspas de abrir, de fechar e retas agora são diferentes
- A Marlo Sans usa os espaços e o kerning da Geist (OFL); a Display tem os dela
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

Abra `http://localhost:8042/docs/` para a página de teste, ou `/proof/` para a de desenvolvimento (`/proof/?rapido`
mostra a compilação rápida). As imagens acima são geradas por `sources/samples.sh`, que precisa do Google Chrome.

## Licença

[SIL Open Font License 1.1](OFL.txt). A Asta Sans é de 42dot, Chang Song, Jihyun Ha e Beumky Hong. Os espaços e o
kerning da Marlo Sans vêm da [Geist](https://github.com/vercel/geist-font), dos autores do projeto Geist.
