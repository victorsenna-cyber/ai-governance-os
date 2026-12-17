# ORIGEM · unslop (componente externo, cópia congelada)

- **O quê:** skill "unslop", que tira a cara de "feito por IA" de interface: audita a tela, propõe uma direção e corrige em passadas.
- **Autor:** Damir Sokolovsky ([github.com/heydamir/unslop](https://github.com/heydamir/unslop)).
- **Licença:** CC BY 4.0 (`LICENSE` ao lado). Uso comercial e adaptação valem, com crédito ao autor e indicação do que mudou. Nada foi mudado nos arquivos copiados.
- **De onde veio:** o arquivo `.zip` do repositório público do autor, conferido pelo SHA-256 de cada arquivo (tabela abaixo).
- **Entrada:** como componente externo, pelo item 6 da lista fechada (`CLAUDE.md` §5.2): teste isolado primeiro, entrada só com plano, a palavra de {{OPERADOR}} e um veredito de CIO do modelo de cima que diz o que entra, o que fica de fora e como se usa (as regras de uso estão em `USO-NA-CASA.md`).
- **Atualização:** nenhuma automática. Uma versão nova só entra por nova passada de CIO, comparando as impressões digitais abaixo.

## Impressões digitais (SHA-256) dos arquivos copiados, sem alteração

| Arquivo | SHA-256 |
|---|---|
| `SKILL.md` | `54e74d73afedb70dd556495f03a13ab7a5724b948cad20c3c7452684f3cb65e9` |
| `LICENSE` | `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411` |
| `references/effects.md` | `ded4f679e22843a8f68860e6cda0396fa8b8fa27202400e08337143b485c86a4` |
| `references/refs.md` | `12a70ce17d574914ea69eb0809e5a9605de044df1b66619159c6d0b38d6b8353` |
| `references/rtl.md` | `d33ad69324e2b7c27107185f3fc99e50ba0f7f81b7c67c4e4f53e59cd5802be4` |
| `references/signs.md` | `ed051b2ed17758145ff5563a3b20fbc9203380f882130b1f25bf6c2e22b69120` |
| `references/tokens.md` | `b8beace96055e8097ff5a788b874e290393de56eff946bc1c650cc445e8965c2` |
| `references/visuals.md` | `7247da579d2d95ace1e051b867c757bd1e05aa02f3ab8dea0ead4cd4bf14d7d7` |

## O que ficou de fora, e por quê
- **`scripts/snapshot.mjs`:** abre URL num navegador automatizado e pede o Playwright sem versão fixada. Temos o código das nossas telas e não precisamos capturar site.
- **`scripts/story.mjs` e `scripts/story-path.mjs`:** montam um vídeo com o crédito do autor e chamam o ffmpeg. É peça de divulgação dele.
- **`references/refs/*.webp` (1,3 MB):** imagens de exemplo do autor, que servem de referência e não são material nosso.
- **`examples/`, `test/`, `.claude-plugin/` e `agents/openai.yaml`:** demonstração, teste e instalação como plugin. A instalação puxa de um repositório vivo, e aqui só entra cópia congelada.
- **A geração de imagem por ferramenta paga** (fal, Replicate, Higgsfield), que o `SKILL.md` sugere: não se usa. É dinheiro e componente novo.
