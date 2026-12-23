# Testes e mudanças no código

## O que já funcionou em PCs de verdade

Em dois notebooks com Ubuntu 26.04 (GNOME 50.1), desde 22/12/2026. O PC do mouse usa o pacote `.deb` do Deskflow 1.27.0, e o outro, o do Flathub.

- A seta e o teclado vão e voltam.
- O botão liga e desliga. No outro PC, da segunda vez em diante, só pede a senha.
- Texto e print passam nos dois sentidos, e a conexão não cai depois de um print.
- Bloquear a tela do PC do mouse pausa o botão, e ele pede a permissão de novo depois do desbloqueio.

Esses PCs usam a versão anterior do botão, com os nomes deles escritos no instalador. O resto é quase igual.

## O que só foi visto na simulação

Em dois Ubuntus simulados, com o Deskflow 1.27.0 e as janelas de permissão de verdade:

- O caminho inteiro, com o pacote `.deb` nos dois: conectar pelas janelas do Deskflow, instalar, ligar, usar a seta, o teclado e o copiar e colar, desligar, ligar de novo e remover.
- O instalador descobrir sozinho qual é cada PC.

Só com um Deskflow de mentira:

- O PC do mouse com o Deskflow do Flathub.
- O instalador achar o nome do PC do mouse pelo endereço. Nos PCs de verdade, só a busca do nome foi conferida.

## O que ainda não foi testado

- Outras distribuições, outras versões do GNOME, KDE e PCs ARM.
- Mais de dois PCs.
- Muitas horas seguidas de uso, e o firewall ligado.

## Como rodar os testes

Os rápidos levam uns 25 segundos:

```bash
bash botao-mouse/testes/rodar.sh
```

Para rodar todos, uns 6 minutos:

```bash
bash botao-mouse/testes/rodar.sh tudo
```

Também dá para escolher pelo nome, como em `rodar.sh texto fio`. Com `VER=1` na frente, aparece cada conferência. É preciso um Ubuntu 26.04 com o Deskflow 1.27, `bubblewrap`, `python3-gi`, `gir1.2-gtk-3.0` e, para o quadro de fotos, `python3-pil`.

**Use sempre o `rodar.sh`.** Ele dá a cada teste pasta, barramento, rede e programas próprios. Rodado fora dele, um teste pode derrubar serviços da sua sessão.

| Nome | O que confere |
|---|---|
| `montagem` | o `instalar.sh` saiu mesmo deste código |
| `botao` | clique, senha errada, permissão fechada, tela bloqueada, travamento, queda e volta, menu do copiar e colar, registro que não enche com o outro PC desligado |
| `ponta` | o botão do outro PC, com um Deskflow de mentira: liga, religa, desliga e não deixa nada rodando |
| `instalador` | nos dois PCs, com `.deb` e com Flathub: para sem mexer em nada quando falta algo, instala, atualiza e remove |
| `deskflow` | o Deskflow de verdade aceita a configuração; sem a permissão, o botão desliga |
| `texto` | ida e volta entre dois Ubuntus simulados, cópias em rajada, 1 MB e o que não pode passar |
| `teclado` | Ctrl+C e Ctrl+V de verdade num editor, nos dois sentidos, com acento e emoji |
| `imagem` | Print Screen de verdade num PC e Ctrl+V no outro, ponto a ponto igual; imagens de até 21 MB; memória devolvida |
| `formatos` | "Copiar imagem" do navegador, célula de planilha, texto de programa antigo e leitura bem na hora em que chega outra coisa |
| `retido` | senha marcada, arquivo e o que já estava copiado antes de ligar não passam, nem depois que o programa que copiou fecha |
| `lento` | print por uma rede lenta, cópia feita no meio do caminho e queda com o print pela metade |
| `antigo` | conversa com um programa que só conhece a versão 1 da conversa, só de texto |
| `seguranca` | recusa quem não tem chave, quem tem chave desconhecida, quem finge ser o PC do mouse e pedido grande demais |
| `quedas` | o outro lado fecha, trava e volta; porta ocupada; sem XWayland |
| `fio` | a rede some no meio, e o que foi copiado nesse tempo ainda chega |
| `junto` | os dois botões, o clique em Ligar e o copiar e colar, tudo ao mesmo tempo |
| `dozero` | o caminho inteiro, com o Deskflow de verdade: conectar, instalar, ligar, usar, desligar, ligar de novo e remover |
| `senha` | uma cópia isolada do serviço de senhas do Ubuntu, com a pasta que ele não vigia |
| `fotos` | fotografa o menu em quatro situações |

Os simulados usam o GNOME de verdade, sem tela. Rode um par por vez: com pouca memória livre, dois pares juntos não respondem a tempo. Num PC ocupado, um teste também pode falhar só por demora. Rode de novo sozinho antes de procurar um defeito.

## Mudar o código

1. Edite em `botao-mouse/`. O `instalar.sh` da raiz é gerado, não mexa nele.
2. Gere o `instalar.sh` de novo:

```bash
python3 botao-mouse/montar.py
```

3. Rode os testes.
4. Instale nos seus PCs com `bash instalar.sh`. O mouse compartilhado para até você clicar em **Ligar**.

O botão depende das mensagens do Deskflow 1.27. Se ele mudar, confira a função `_entender` em `mouse_compartilhado.py`.

Ao relatar um problema, mande as últimas linhas do registro. Ele não guarda teclas nem o que foi copiado, mas mostra os nomes e os endereços dos PCs na rede: apague se não quiser publicar.
