# Por que foi feito assim

## O que foi escolhido

| Escolha | Motivo |
|---|---|
| Deskflow 1.27 | tem as correções para Wayland; a versão do apt no Ubuntu 26.04 é a 1.26 |
| Ícone pela extensão de indicadores | já vem no Ubuntu; uma extensão nova poderia quebrar a cada versão do GNOME |
| Senha pelo polkit, com `auth_self` | o Ubuntu mostra a janela e confere; o botão nunca vê a senha |
| Copiar e colar num programa separado | se ele falhar, o mouse continua |
| As mesmas chaves do Deskflow | não cria senha nova, e só o PC já confirmado entra |
| Enviar assim que é copiado | não depende da hora em que a seta muda de tela |
| Mandar o print por fora do Deskflow | era o print, dentro do Deskflow, que derrubava a conexão |
| Uma janela só para entregar texto e imagem | com uma para cada, quem colasse bem na hora da troca ficava esperando para sempre; apareceu nos testes |
| Entregar o PNG sem abrir | não perde qualidade, gasta menos memória, e o programa não precisa decifrar a imagem |
| O instalador é um arquivo só | é fácil de baixar, de ler e de levar para outro PC |

## O que foi descartado

| Ideia | Por que não |
|---|---|
| Copiar e colar do Deskflow | com o PC do mouse no GNOME 50, [não funciona](https://github.com/deskflow/deskflow/issues/10448) |
| GSConnect | tem um [defeito aberto](https://github.com/GSConnect/gnome-shell-extension-gsconnect/issues/2244) ao enviar o que foi copiado no Ubuntu, e a versão do apt não funciona no GNOME 50 |
| Copiar arquivos | aumenta muito o que um PC pode fazer no outro; para isso há pasta compartilhada, nuvem e pen drive |
| Lembrar a permissão no PC do mouse | o GNOME 50 não oferece isso para quem captura o mouse |

## Quando rever

- **GNOME 51 (Ubuntu 26.10):** o copiar e colar do Deskflow pode passar a funcionar no PC do mouse. Antes de trocar, teste com um print grande, porque era isso que derrubava a conexão.
- **Atualização do Deskflow:** o botão entende as mensagens da versão 1.27. Se elas mudarem, ele pode não perceber que conectou. As que ele usa estão em [como-funciona.md](como-funciona.md#como-ler-o-registro).
