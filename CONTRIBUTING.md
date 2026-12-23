# Contribuindo

## Testes

```bash
(cd rice && python3 -m unittest discover -s tests)
node --test plugins/*/tests/*.test.mjs rice/adapters/opencode/tests/*.test.mjs
```

Python 3.14 (o do Omarchy) e Node 22, sem pacotes de pip ou npm. Os testes do instalador exigem `jq` e `setsid` (util-linux). Os que precisam de ImageMagick, PyGObject ou do próprio Omarchy são pulados quando falta; `-v` mostra quais.

`plugins/rice-island/tests/probes/run.sh` testa páginas QML fora da tela. Precisa do Quickshell e do Omarchy, usa a rede e não roda no CI.

## Depois de atualizar o Omarchy

Rode `python3 rice/tools/make_agents_panel.py` e faça o commit do resultado: a página Agentes é gerada do painel do Omarchy instalado. Se a versão mudou, atualize-a no README.

## Antes do push

```bash
bash rice/tools/varredura.sh
bash rice/tools/varredura.sh --historico
```

Procura dado pessoal e segredo nos arquivos (com `--historico`, também nos commits). Palavras suas que nunca podem ser publicadas vão, uma por linha, em `~/.config/rice-omarchy/varredura.txt`, fora do git.

## Onde estão as decisões

[`docs/superpowers/specs/`](docs/superpowers/specs/) tem os specs; [`PRODUCT.md`](PRODUCT.md) e [`DESIGN.md`](DESIGN.md), o produto e o visual.

## Estilo

Python usa a biblioteca padrão (o `gi` só onde o sistema exige), e os arquivos do usuário são gravados em um temporário e trocados com `os.replace`. Nos plugins, a lógica fica em arquivos `.js` testados com Node e o QML cuida da tela; textos da interface vão em `i18n/` (`en.json` e `pt-BR.json`). Comentários explicam o porquê, quase sempre em português. Testes não leem o perfil de quem os roda (`rice/tests/isolado.py`) e trocam os agentes por programas falsos.
