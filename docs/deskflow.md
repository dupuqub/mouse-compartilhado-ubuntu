# Instalar o Deskflow e conectar os dois PCs

Isto é feito uma vez só. No fim, a seta já passa de um PC para o outro, e daí em diante quem cuida é o [botão](../README.md#instalar).

O **PC do mouse** é aquele em que o mouse e o teclado estão ligados. O **outro PC** é o que os recebe. A janela do Deskflow não tem tradução para o português, por isso os nomes dela aparecem aqui em inglês.

## 1. Instalar, nos dois PCs

O Deskflow do `apt` é o 1.26, sem as correções para o Wayland. Use o pacote oficial do 1.27, no Terminal:

```bash
wget https://github.com/deskflow/deskflow/releases/download/v1.27.0/deskflow-1.27.0-ubuntu-resolute-x86_64.deb
```

```bash
echo "b8972871a0a1d9958968696bceafb28571ad50d17b2d35ae8149a95a28fd7fa3  deskflow-1.27.0-ubuntu-resolute-x86_64.deb" | sha256sum -c
```

O segundo comando confere se o arquivo chegou inteiro. Se ele reclamar, apague o arquivo e baixe de novo. Depois:

```bash
sudo apt install ./deskflow-1.27.0-ubuntu-resolute-x86_64.deb
```

O Deskflow do [Flathub](https://flathub.org/apps/org.deskflow.deskflow) também serve. Para PCs ARM, há um arquivo próprio na [página da versão 1.27.0](https://github.com/deskflow/deskflow/releases/tag/v1.27.0).

Se o firewall do PC do mouse estiver ligado, [libere as portas](problemas.md#o-firewall-está-ligado) antes de continuar.

## 2. No PC do mouse

1. Abra o Deskflow. Ele pergunta se pode procurar atualizações: responda como preferir.
2. Escolha **Use this computer's keyboard and mouse**.
3. Anote o número que aparece em **Suggested IP**, no alto, à direita.
4. Clique em **Start**.
5. O Ubuntu abre a janela **Capturar entrada**. Ligue a chave e clique em **Compartilhar**. Se não vir essa janela, ela está atrás da do Deskflow.

## 3. No outro PC

1. Abra o Deskflow e escolha **Use another computer's mouse and keyboard**.
2. Em **Connect to**, escreva o número que você anotou e clique em **Connect**.

Os dois PCs precisam ter nomes diferentes em **This computer's name**. Se forem iguais, mude um deles no lápis ao lado do nome.

## 4. Comparar os códigos

Os dois PCs mostram esta janela:

![Janela do Deskflow com dois desenhos feitos de letras e símbolos](../imagens/deskflow-codigos.png)

**Os dois desenhos têm que ser iguais nas duas telas.** Se forem, clique em **Yes** nos dois PCs. Se algum for diferente, clique em **No**: pode haver outro aparelho no meio do caminho.

É essa conferência que garante que ninguém mais entre na conversa.

Se a janela não aparecer num dos PCs, clique nele em **Stop** ou **Disconnect** e ligue de novo. Quando o PC está ocupado, o Deskflow às vezes deixa de mostrá-la.

## 5. Dizer de que lado está o outro PC

No PC do mouse, um aviso diz que o outro foi aceito. Clique em **OK**, e esta janela abre:

![Janela do Deskflow com os dois PCs lado a lado numa grade](../imagens/deskflow-lado.png)

1. Arraste o outro PC para o lado em que a tela dele está na sua mesa, encostado no PC do mouse.
2. Clique em **Save**.
3. A janela **Capturar entrada** aparece de novo. Permita outra vez.

## 6. Dar a permissão no outro PC

No outro PC, o Ubuntu abre a janela **Área de trabalho remota**:

1. Ligue **Permitir interação remota**.
2. Se aparecer **Permitir acesso à área de transferência**, confira que essa chave ficou desligada, em cinza. Ela já causou quedas quando alguém tirava um print. O botão tem o seu próprio copiar e colar.
3. Deixe **Lembrar desta seleção** marcado e clique em **Compartilhar**.

## 7. Testar

No PC do mouse, leve a seta até a borda do lado do outro PC. Ela tem que aparecer na outra tela, e o teclado vai junto.

Se passou, está pronto: [instale o botão](../README.md#instalar) nos dois PCs. Não precisa fechar o Deskflow, o botão faz isso quando liga.

## O que não mudar

Em **Edit > Preferences**, na aba **Network**, deixe marcados **Enable TLS Encryption** e **Require client certificates**. Os dois já vêm assim, e o instalador do botão não continua se um deles estiver desligado.
