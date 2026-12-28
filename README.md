# Agente de prospecção

Agente de IA que encontra comércios sem site próprio e faz o primeiro contato pelo WhatsApp.
Criado por Nicholas Garcia Pinheiro com Claude Code, para uso na própria prospecção.

## Como funciona

1. **Busca:** o agente procura comércios no mapa com o Firecrawl.
2. **Filtro:** `gerar_lista.py` separa quem não tem site próprio e tem celular. Só Instagram, página de links ou de agendamento conta como "sem site".
3. **Cumprimento:** `enviar.py` indica os contatos do horário e abre a conversa com o texto pronto. O agente confere a tela e envia.
4. **Proposta:** só vai para quem respondeu de verdade. Resposta automática não conta.
5. **Conversa:** depois da proposta, quem responde é uma pessoa.

O papel do agente está em `instrucoes-do-agente.md`. As regras que não podem falhar ficam no código: limite de 28 cumprimentos por dia, horários permitidos, folgas e nenhum contato repetido.

## Testar o filtro com dados fictícios

```bash
python gerar_lista.py exemplo/busca-exemplo.json
```

Resultado esperado: 2 novos e 2 descartados (um tem site, o outro não tem celular). Não precisa instalar nada além do Python 3.
`enviar.py abrir` e `enviar.py ver` funcionam só no Windows, com o WhatsApp instalado.

## Dados e limites

- Contatos reais não fazem parte deste repositório (veja o `.gitignore`).
- Mensagens automáticas a quem não pediu contato podem violar as regras do WhatsApp e levar ao bloqueio do número.
