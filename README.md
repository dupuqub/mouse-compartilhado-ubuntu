# Mouse compartilhado no Ubuntu

[In English](README.en.md)

Use um mouse e um teclado só em dois PCs com Ubuntu 26.04, como se fossem um PC com dois monitores. A seta sai pela borda de uma tela e entra na outra, e o teclado vai junto. O que você copia num PC, texto ou print, cola no outro.

![O menu do botão em quatro situações](imagens/menu.png)

Quem leva o mouse e o teclado pela rede é o [Deskflow](https://github.com/deskflow/deskflow), um programa livre. Este projeto acrescenta o que fez falta no dia a dia:

- **Um botão na barra do topo.** Liga com a senha do PC, religa sozinho se cair e diz o que está acontecendo.
- **Copiar e colar texto e imagem.** O Deskflow 1.27 [ainda não faz isso](https://github.com/deskflow/deskflow/issues/10448) quando o PC do mouse usa o GNOME 50, o do Ubuntu 26.04.
- **Prints sem queda.** Com a permissão da área de transferência ligada, tirar um print no outro PC derrubava a conexão do Deskflow por alguns segundos.

## O que precisa

- Dois PCs com Ubuntu 26.04 (GNOME 50, Wayland), na mesma rede.
- O Deskflow 1.27 nos dois, já se conectando. Se ainda não fez isso, siga [este passo a passo](docs/deskflow.md).

Aqui, o **PC do mouse** é aquele em que o mouse e o teclado estão ligados. O **outro PC** é o que os recebe.

## Instalar

Faça isto nos dois PCs, no Terminal, sem `sudo`:

```bash
wget -O instalar.sh https://raw.githubusercontent.com/dupuqub/mouse-compartilhado-ubuntu/main/instalar.sh
```

```bash
bash instalar.sh
```

O instalador descobre sozinho qual é cada PC e diz qual achou. Na primeira vez, ele espera um Enter e pede a senha, só para registrar no Ubuntu o texto da janela de senha do botão. É um arquivo de texto: leia antes de rodar, se quiser.

Para atualizar, baixe e rode de novo. Para tirar tudo o que ele pôs:

```bash
bash instalar.sh remover
```

## Usar

1. Nos dois PCs, clique no ícone de mouse na barra do topo, depois em **Ligar**, e digite a senha do PC.
2. No PC do mouse, na janela **Capturar entrada**, ligue a chave e clique em **Compartilhar**. O GNOME 50 pede isso toda vez que você liga o botão ou desbloqueia a tela.
3. No outro PC, só na primeira vez, aparece a janela **Área de trabalho remota**. Ligue **Permitir interação remota**, deixe **Lembrar desta seleção** marcado e clique em **Compartilhar**. Se também aparecer **Permitir acesso à área de transferência**, deixe essa chave desligada, em cinza.
4. Leve a seta até a borda da tela do lado do outro PC.

Para copiar e colar, use Ctrl+C ou tire um print num PC, e dê Ctrl+V no outro.

## Bom saber antes

- **Tudo o que você copia vai na hora para o outro PC**, inclusive os prints. Para desligar só essa parte, desmarque **Copiar e colar** no menu do botão.
- Passam textos de até 1 MB e imagens de até 20 MB. Arquivos não passam. O que um gerenciador de senhas marca como senha também não, mas uma senha copiada de um bloco de notas passa como texto comum.
- A conexão é criptografada, e só entra o PC cujo código você aceitou no Deskflow. Não há acesso remoto: um PC não abre arquivos nem vê a tela do outro. [Detalhes](docs/como-funciona.md#segurança).
- **Se o mouse e o teclado travarem no PC do mouse**, aperte `Super+Shift+Esc`. É um [defeito conhecido do GNOME 50](docs/problemas.md#o-mouse-e-o-teclado-travaram).
- O botão e os avisos são em português.

## O que já foi testado

É usado de verdade desde 22/12/2026 em dois notebooks com Ubuntu 26.04: o mouse, o teclado, o botão, e texto e imagem nos dois sentidos. O instalador desta página é mais novo e, por enquanto, só rodou em dois Ubuntus simulados, com o Deskflow de verdade. Em [docs/testes.md](docs/testes.md) está o que foi visto em cada caso e o que ainda não foi testado.

O código foi escrito com a ajuda do Claude Code. Se algo não funcionar no seu PC, [abra um relato](https://github.com/dupuqub/mouse-compartilhado-ubuntu/issues).

## Mais

| | |
|---|---|
| [docs/deskflow.md](docs/deskflow.md) | instalar o Deskflow e conectar os dois PCs |
| [docs/problemas.md](docs/problemas.md) | o que pode dar errado e como resolver |
| [docs/como-funciona.md](docs/como-funciona.md) | as peças, as portas, a segurança e o que fica em cada PC |
| [docs/decisoes.md](docs/decisoes.md) | por que foi feito assim, e o que foi descartado |
| [docs/testes.md](docs/testes.md) | como testar e como mudar o código |

Licença [MIT](LICENSE). Este projeto não é ligado ao Deskflow, ao GNOME nem ao Ubuntu.
