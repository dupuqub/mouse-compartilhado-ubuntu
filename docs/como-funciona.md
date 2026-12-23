# Como funciona

## As peças

| Peça | O que faz | Porta |
|---|---|---|
| Deskflow 1.27 | leva a seta e as teclas de um PC para o outro | 24800/TCP no PC do mouse |
| `mouse_compartilhado.py` | o botão: ícone, senha, abre o Deskflow e o mantém funcionando | nenhuma |
| `copiar_colar.py` | leva textos e imagens copiados, só enquanto os dois estão conectados | 24801/TCP no PC do mouse |

O PC do mouse é o **servidor** do Deskflow, e o outro PC é o **cliente**. É sempre o outro PC que procura o do mouse, e ele nunca abre porta.

## O botão

É um programa em Python que põe um ícone na barra do topo, pela extensão de indicadores que já vem no Ubuntu. Ele acompanha o que o Deskflow escreve e mostra a situação no menu:

| O menu mostra | Quer dizer |
|---|---|
| Mouse compartilhado desligado | nada está rodando |
| Esperando a senha deste PC | a janela de senha está aberta |
| Clique em Compartilhar na janela… | falta a permissão do Ubuntu |
| Esperando o outro PC, ou Procurando o outro PC | ligado, mas o outro ainda não entrou |
| Conectado ao outro PC | funcionando |
| Caiu, religando… | o Deskflow fechou e vai abrir de novo |
| Pausado: tela bloqueada | volta quando você desbloquear |

**Senha.** Quem mostra a janela e confere a senha é o Ubuntu (polkit, ação `local.mouse-compartilhado.ligar`). O botão só recebe "sim" ou "não". A senha serve para confirmar que é você; não dá permissão de administrador a nada.

**Religar.** Se o Deskflow fechar, o botão tenta de novo depois de 0,5, 1, 3, 8 e 15 segundos. Ele desiste depois de 3 fechamentos rápidos seguidos no PC do mouse, ou 5 no outro.

**Endereço.** Antes de abrir, o outro PC procura o do mouse pelo nome na rede, como `fulano.local`, e atualiza o endereço. Assim, continua funcionando se o roteador mudar o número.

**Permissão.** No PC do mouse, o GNOME 50 não deixa lembrar a janela **Capturar entrada**, por isso ela sempre volta. No outro, a permissão fica guardada: a chave dela no `Deskflow.state`, e a lista no GNOME. Quando o botão a refaz, apaga só a chave. A entrada antiga continua na lista, sem uso. O serviço se chama `app-org.deskflow.deskflow@mouse.service` porque é pelo nome que o Ubuntu sabe qual aplicativo está pedindo.

**O que ele muda no Deskflow.** No `Deskflow.conf`, o registro passa a ser detalhado e vai para o botão, o copiar e colar do próprio Deskflow fica desligado no PC do mouse, e o endereço do PC do mouse é atualizado no outro.

## O copiar e colar

É um programa à parte. Se ele falhar, o mouse e o teclado continuam.

- **O que passa:** texto de até 1 MB e imagem de até 20 MB, assim que são copiados. Todo print entra aqui, porque o Ubuntu já copia o print quando ele é tirado.
- **O que não passa:** arquivos, o que já estava copiado antes de ligar e o que um gerenciador de senhas marca como senha. Senha sem essa marca passa como texto comum.
- **Quando o programa que copiou fecha:** o Ubuntu guarda só o texto e o oferece de novo, sem dizer que era senha, arquivo ou o endereço de uma imagem. O terminal copia do mesmo jeito, então só dá para saber pelo conteúdo: o programa guarda na memória uma marca (SHA-256) do que não passou e não manda o que tiver a mesma marca.
- **Imagem:** vai em PNG, do jeito que o programa de origem entregou, sem refazer nem perder qualidade.
- **Texto e imagem juntos:** planilhas copiam os dois, e aí passa o texto. "Copiar imagem" no navegador também, mas ali o texto é só o endereço dela, e passa a imagem. Dá para saber pelo HTML que vai junto.
- **Durante uma queda:** ele continua aberto por 30 segundos. O que foi copiado há menos de 30 segundos vai de novo quando a conexão volta, até um print que tinha parado no meio. Se copiaram nos dois PCs, vale o mais recente.
- **Como enxerga o que foi copiado:** no Wayland, só o programa que está na frente vê a área de transferência. O XWayland recebe uma cópia dela, e é por ele que o programa acompanha (GTK 3 com `GDK_BACKEND=x11`).

**A conversa entre os dois.** Cada mensagem tem 1 letra de tipo, 4 bytes de tamanho e o conteúdo. Com 16 segundos de silêncio, a conexão é refeita.

| Tipo | O que leva |
|---|---|
| `O` | olá, com `mouse-compartilhado 2`; o número é a versão da conversa, e a 1 só levava texto |
| `T` | um texto em UTF-8, com 4 bytes antes dizendo há quantos milissegundos foi copiado |
| `I` | uma imagem em PNG, com os mesmos 4 bytes antes; só é mandada para quem disse olá com 2 ou mais |
| `V` | estou vivo, a cada 5 segundos |
| `F` | fechei de propósito, não guarde nada para depois |

## Segurança

- **Criptografia:** o Deskflow e o copiar e colar usam TLS. O copiar e colar usa as mesmas chaves do Deskflow.
- **Quem entra:** só o PC cujo código você aceitou no Deskflow. Os dois lados conferem um ao outro, pelo SHA-256 do certificado guardado em `trusted-clients` (no PC do mouse) e `trusted-servers` (no outro).
- **Rede:** o copiar e colar só aceita endereços da rede local, e a porta fecha quando o botão desliga.
- **Registro:** as teclas não são gravadas, nem o que foi copiado, nem o tamanho. Só aparece que um texto ou uma imagem foi enviado ou recebido.
- **Sem acesso remoto:** não há SSH nem outro jeito de abrir arquivos ou ver a tela de um PC pelo outro. Mas quem está com o mouse e o teclado comanda os dois PCs, como se estivesse sentado na frente deles.

## O que fica em cada PC

| Lugar | O que é |
|---|---|
| `~/.local/share/mouse-compartilhado/` | o botão, o copiar e colar e os ícones |
| `~/.config/systemd/user/app-org.deskflow.deskflow@mouse.service` | abre o botão quando você entra na sessão; ele sempre começa desligado |
| `/etc/polkit-1/actions/local.mouse-compartilhado.policy` | o texto da janela de senha |
| `~/.local/state/mouse-compartilhado/deskflow.log` | o registro, com até 2 MB e mais um arquivo antigo |
| `~/.local/state/mouse-compartilhado/copiar-e-colar-desligado` | existe quando essa opção está desmarcada |

O que é do Deskflow fica em `~/.config/Deskflow/`, se ele veio do pacote `.deb`, ou em `~/.var/app/org.deskflow.deskflow/`, se veio do Flathub.

## Como ler o registro

| Mensagem | Quer dizer |
|---|---|
| `setting up input capture session` ou `setting up remote desktop session` | vai pedir a permissão ao Ubuntu |
| `connected to eis` | a permissão foi dada |
| `client "NOME" has connected` ou `has disconnected` | no PC do mouse: o outro entrou ou saiu |
| `connected to server` ou `disconnected from server` | no outro PC: achou ou perdeu o do mouse |
| `server is dead` | no outro PC: ficou 9 segundos sem ouvir o do mouse e desconectou |
| `clipboard still not enabled ... continuing without it` | no outro PC: a permissão da área de transferência está desligada, como deve ser |
| `BOTAO: procurei o outro PC 300 vezes seguidas` | no outro PC: o do mouse ficou desligado ou fora da rede; só as 3 primeiras tentativas aparecem por extenso |
| `BOTAO: copiar e colar: conectado` | o copiar e colar está funcionando |
| `BOTAO: copiar e colar: imagem enviada` ou `imagem recebida` | um print passou; `texto enviado` e `texto recebido` são o mesmo para textos |
| `BOTAO: copiar e colar: ignorado ...` | o que foi copiado ficou só neste PC: arquivo, senha marcada, grande demais ou sobra de um programa que fechou |
