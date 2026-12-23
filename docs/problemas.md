# Problemas e soluções

O registro fica em `~/.local/state/mouse-compartilhado/deskflow.log`, nos dois PCs. [Como ler o registro](como-funciona.md#como-ler-o-registro).

## A conexão cai depois de um print

**O que acontece:** a seta volta sozinha para o PC do mouse, e a conexão retorna alguns segundos depois.

**Causa:** no outro PC, a permissão **Permitir acesso à área de transferência** estava ligada. Todo print vai para a área de transferência, e o Deskflow 1.27 travava ao mandar a imagem para o PC do mouse. Depois de 9 segundos sem resposta, ele desconecta.

**Como sabemos:** um print de 928 x 713 tem 1.984.992 bytes em bitmap de 24 bits, e o PC do mouse recebeu 1.990.643 bytes logo antes de a conexão cair. Com a permissão desligada, as quedas pararam.

**Solução:** com o botão, isso não deve acontecer. Ele desliga o copiar e colar do Deskflow no PC do mouse, e aí nada passa por ali, mesmo que a permissão tenha ficado ligada. O instalador também pede a permissão de novo, uma vez, para você deixar essa chave desligada. Para refazer à mão, no outro PC, clique em **Desligar** no botão, rode o comando abaixo e clique em **Ligar**. Se o Deskflow veio do Flathub, acrescente ` --flatpak` no fim:

```bash
python3 -I ~/.local/share/mouse-compartilhado/mouse_compartilhado.py cliente --refazer-permissao
```

## A conexão cai por alguns segundos, sem motivo aparente

Costuma ser o Wi-Fi. O Ubuntu deixa ligada a economia de energia dele, e em algumas placas isso faz o PC ficar uns segundos sem responder. Tivemos uma queda assim, uma única vez, e não conseguimos provar a causa. Se acontecer com você, este é o primeiro teste, nos dois PCs. Veja o nome da sua rede:

```bash
nmcli -f NAME,TYPE connection show --active
```

Desligue a economia de energia só nela, trocando `NOME DA REDE`:

```bash
nmcli connection modify "NOME DA REDE" 802-11-wireless.powersave 2
```

Depois desligue e ligue o Wi-Fi. Gasta um pouco mais de bateria. Para voltar ao que era, use `0` no lugar do `2`.

## O outro PC não conecta

Confira nesta ordem:

1. O botão está ligado nos dois PCs?
2. Os dois estão na mesma rede? Rode `hostname -I` em cada um: os endereços costumam começar com os mesmos três números. Redes de visitantes e de empresas às vezes não deixam um PC falar com o outro.
3. O nome do outro PC está cadastrado no Deskflow do PC do mouse? O nome tem que ser igual nos dois, letra por letra. Veja em [deskflow.md](deskflow.md#5-dizer-de-que-lado-está-o-outro-pc).
4. As versões do Deskflow são iguais? Rode `dpkg -s deskflow`, ou `flatpak info org.deskflow.deskflow` se ele veio do Flathub.
5. O firewall do PC do mouse está ligado? Veja [abaixo](#o-firewall-está-ligado).

## O instalador para e diz que falta algo

Ele não mexe em nada antes de terminar as conferências, então pode rodar de novo à vontade.

| O que ele diz | O que fazer |
|---|---|
| o Deskflow ainda não foi instalado e aberto neste PC | siga [deskflow.md](deskflow.md) |
| o Deskflow ainda não sabe se o mouse está neste ou no outro | abra o Deskflow e escolha uma das duas opções da janela |
| os dois PCs ainda não se conectaram pelo Deskflow | conecte uma vez pela janela do Deskflow e aceite os códigos nos dois PCs |
| a criptografia ou a confirmação dos códigos está desligada | no Deskflow, em **Edit > Preferences > Network**, ligue **Enable TLS Encryption** e **Require client certificates** |
| os ícones de aplicativos na barra do topo estão desligados | ligue **Ubuntu AppIndicators** no aplicativo **Extensões** |

## A seta sai pelo lado errado

No PC do mouse, desligue o botão, abra o Deskflow, clique em **Configure Server** e arraste o outro PC para o lado certo. Feche o Deskflow e ligue o botão.

## O botão diz que a senha não foi confirmada

Se a janela de senha nem abre, o Ubuntu ainda não conhece o pedido do botão. Isso acontece quando a pasta `/etc/polkit-1/actions` acabou de ser criada: o Ubuntu só vigia as pastas que já existiam quando ligou. O instalador já resolve isso. À mão, reinicie o PC ou rode:

```bash
sudo systemctl reload polkit.service
```

Para conferir, este comando deve mostrar o nome do pedido:

```bash
pkaction --action-id local.mouse-compartilhado.ligar
```

## A janela Capturar entrada aparece toda vez

É assim mesmo no PC do mouse. O GNOME 50 não deixa lembrar essa permissão, e bloquear a tela também a encerra.

## O copiar e colar não funciona

| O menu mostra | Provável motivo |
|---|---|
| (esperando o outro PC) | o botão de lá está desligado ou está com essa opção desmarcada, ou o firewall não deixa passar a porta 24801 |
| (não abriu) | falta o pacote `gir1.2-gtk-3.0`, o XWayland não está aberto ou a porta 24801 está ocupada |
| nada de diferente | o que foi copiado é arquivo, senha marcada, texto de mais de 1 MB ou imagem de mais de 20 MB |
| nada de diferente, e foi no terminal | o mesmo texto já estava copiado antes de ligar; copie mais uma vez |

As linhas `BOTAO: copiar e colar:` do registro dizem o que houve.

## O firewall está ligado

O firewall do Ubuntu (ufw) vem desligado. Se o seu está ligado, libere as duas portas no PC do mouse, só para a rede local. Troque `192.168.0.0/24` pela sua rede:

```bash
sudo ufw allow proto tcp from 192.168.0.0/24 to any port 24800,24801
```

## O mouse e o teclado travaram

É um [defeito do GNOME 50](https://github.com/deskflow/deskflow/issues/10305) que pode aparecer no PC do mouse, segundo os relatos depois de horas ou dias de uso. Os desenvolvedores do Deskflow acham que o GNOME 51 já o corrige. Tente nesta ordem:

1. Aperte `Super+Shift+Esc` (Super é a tecla Windows).
2. Num notebook, feche a tampa por uns 5 segundos e abra. O PC bloqueia a tela, e isso encerra a captura.
3. Segure o botão de ligar até desligar. O que não foi salvo se perde.

As duas primeiras saídas foram conferidas no código do GNOME, mas ainda não numa trava de verdade, que nunca aconteceu nos nossos PCs.

## A seta anda arrastada no outro PC

Quase sempre é o Wi-Fi. Meça a partir do PC do mouse com `ping NOME.local`: respostas de poucos milissegundos são normais, e picos de centenas atrasam a seta. Wi-Fi de 5 GHz ou cabo costumam resolver.

## Apareceu outro ícone na barra

É o do próprio Deskflow, quando ele é aberto à mão. O do botão é o desenho de um mouse. O do Deskflow some quando você liga pelo botão.
