# Clean Your TV — guia de uso

Clean Your TV oferece uma tela inicial pessoal para sua LG webOS: seus apps na sua ordem, sem linhas patrocinadas neste menu. Instale pelo computador ou por um celular Android; depois o computador pode ficar desligado.

## 1. Baixe o instalador

Toque na imagem do seu dispositivo. Os botões baixam a versão publicada mais recente. No Mac, escolha Apple Silicon (M1 ou mais recente) ou Intel; confira no menu Apple → Sobre Este Mac.

[![Baixar — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Baixar — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Baixar — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Baixar — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Baixar — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

O CYTV No-root Setup requer webOS 4.0 ou posterior. Em versões anteriores, use o instalador no computador.

Se o [Homebrew Channel](../../README.md#install-with-homebrew-channel) mostrar os dois instaladores, use **CYTV Root Setup** apenas em uma TV com acesso root. No Developer Mode sem root, abra **CYTV No-root Setup**. Confirme a inclusão do catálogo. Para uma nova instalação, siga a lista do Setup. Instale o CYTV Home, depois o CYTV Overlay se estiver na lista e, por fim, o CYTV Helper. Volte ao Setup após cada instalação. Ao ver 3/3 (2/2 sem Overlay), abra o Helper e confirme o pareamento da LG.

Se só faltar o Overlay entre os três componentes e o Setup oferecer a instalação, instale-o pelo mesmo catálogo. Se você já tem uma instalação com dois componentes, mantenha o Home e o Helper. Não adicione o Overlay manualmente. Se o Setup oferecer a migração, siga as instruções para verificar no computador se ela é possível.

Se o Setup não conseguir verificar o estado do Helper anterior, confirme que ele está parado e selecione **Check again**.

Se o **CYTV Root Setup** mostrar “**Acesso ao Homebrew negado**” na verificação inicial, a instalação dos pacotes ainda não começou. No webOS 11 ou posterior, se necessário, atualize o Homebrew Channel para a versão 0.8.0 ou posterior. No Root Setup, selecione **Consultar estado**. Se o acesso continuar negado, use o instalador para computador ou Android.

Se a instalação no **CYTV Root Setup** for interrompida, abra o aplicativo novamente e selecione **Consultar estado**. Se aparecer **Continuar operação original**, selecione essa opção em vez de recomeçar.

<a id="escolher-a-edição"></a>

<a id="requisitos"></a>

## 2. Escolher a edição

Ligue a TV e conecte-a à mesma rede doméstica do computador ou celular. Permita ao CYTV acesso à rede local quando solicitado.

- **No-root** — se você não tem acesso root. Prepare o Developer Mode abaixo.
- **Root** — se você já tem acesso root por SSH. O instalador não faz root na TV. Não ative Developer Mode nessa TV; preserve o acesso SSH e os dados de recuperação.

Escolha Root. O instalador seleciona o pacote compatível automaticamente. Se as atualizações automáticas não estiverem disponíveis, leia as limitações antes de confirmar.

Se o instalador oferecer **No-root**, você pode continuar com a conexão SSH root existente. Essa opção dispensa o Developer Mode.

[Guia detalhado de instalação](../INSTALL.md) · [Compatibilidade](../COMPATIBILITY.md)

### Configurar Developer Mode (No-root)

Developer Mode permite ao CYTV instalar apps em uma TV sem root.

1. Na TV, abra LG Apps, procure Developer Mode e instale o app.
2. Abra Developer Mode e entre com sua conta LG Developer. Se necessário, crie uma conta em [LG Developer](https://webostv.developer.lge.com).
3. Ative Dev Mode Status. A TV reiniciará. Depois, abra Developer Mode novamente.
4. Ative Key Server e deixe Developer Mode aberto. Use o IP Address exibido como endereço da TV no CYTV.
5. Digite a Passphrase: os seis caracteres exibidos no Developer Mode da TV. Respeite maiúsculas e minúsculas.

Use o código da TV, não a senha da sua conta LG. Se o código não aparecer, ative Key Server.

O pareamento é uma etapa separada: quando a TV pedir, autorize o CYTV com o controle remoto. Se a TV recusar a solicitação, confirme no CYTV que deseja tentar novamente com a mesma TV.

Se a conexão com o controle remoto da TV for recusada, deixe a TV ligada e verifique no computador o acesso à porta TCP 3001. Em seguida, escolha **Tentar novamente** no instalador para computador.

Se aparecer um aviso na primeira instalação do No-root de que não foi possível ler as entradas HDMI, você pode continuar com os aplicativos encontrados.

Mantenha Developer Mode ativo: antes de o tempo acabar, abra o app e pressione EXTEND com a TV conectada à Internet. Se expirar, a LG pode remover esses apps.

<a id="instalação-e-idioma"></a>

## 3. Abra o instalador

- **Windows x64:** baixe `cytv-windows-x64-desktop.zip`, escolha **Extrair tudo** no Explorador de Arquivos e abra `cytv-desktop/cytv-desktop.exe`. Mantenha a pasta `_internal` ao lado.
- **macOS 13+:** extraia `cytv-macos-arm64.zip` para Apple Silicon ou `cytv-macos-x64.zip` para Intel; mova `cytv.app` para Aplicativos e abra. Permita acesso à rede local. Se uma cópia confiável for bloqueada, use Privacidade e Segurança → Abrir Mesmo Assim; não desative o Gatekeeper.
- **Linux x64:** no Ubuntu 22.04+, Debian 12+ ou Mint 21+, instale `cytv-linux-x64.deb` com o gerenciador gráfico de pacotes e abra Clean Your TV pelo menu. Pode ser necessário acesso à Internet para bibliotecas. Não há pacote Linux ARM.

**Android ARM64:** use um celular ARM de 64 bits com Android 7+ e WebView/Chrome 108+. Abra o APK baixado e permita a instalação dessa fonte se o Android pedir. Abra o CYTV; escolha o idioma no canto superior direito. Atualize sem desinstalar nem apagar dados.

O assistente usa inicialmente o idioma do sistema e salva sua escolha explícita. Na TV, abra **Configurações → Idioma** e escolha um idioma ou a opção automática do sistema. As preferências da TV e do instalador são independentes. Veja os códigos no [índice de idiomas](../LANGUAGES.md).

## 4. Instale na TV

1. No computador, escolha **Configurar minha TV** e selecione a TV na lista. Se ela não aparecer, digite o endereço IP dela ou escolha **Busca ampliada**, selecione sua rede doméstica e clique em **Buscar nesta rede**. A busca entra em contato com outros dispositivos dessa rede. No Android, procure a TV na sua rede e selecione-a, ou digite o endereço IP.
2. Escolha **No-root** ou **Root** e confira a TV selecionada antes de continuar. Para No-root, siga o guia do Developer Mode passo a passo. Se a TV já estiver preparada, você pode pular o guia.
3. No-root: digite o código do Developer Mode e aceite a solicitação na TV. Root: use suas credenciais SSH. Aceite uma nova identidade SSH apenas para sua própria TV em uma rede confiável. Se uma chave salva mudou, pare e investigue.
4. Siga o assistente. Mantenha a TV ligada, a mesma rede e o CYTV aberto até terminar. Não force a parada do app Android.

O link com a estrela na tela de resultados abre o projeto no GitHub. Você pode fechar o instalador sem abrir o link.

**Manutenção → Apenas verificar espaço**. Escolha uma TV pareada com No-root (Developer Mode). Apenas estimativas. Nenhum pacote será enviado.

Home e Helper têm uma estimativa conjunta de espaço. Só os instaladores com um pacote separado de proteção de tela oferecem a opção de 1080p.

Se faltar espaço para o pacote completo na primeira instalação do No-root pelo Developer Mode, o CYTV pode mostrar duas estimativas. Confirme apenas se quiser vídeos 1080p e imagens estáticas sem os vídeos 4K incluídos. Enter cancela. Em caso de interrupção, mantenha a conexão salva e os dados de recuperação. Só é possível concluir a configuração após verificar todos os pacotes. Após uma interrupção, pode ser necessário desinstalar separadamente. Só é possível remover os pacotes verificados desta instalação.

Se a opção 1080p não estiver disponível, veja o motivo abaixo da estimativa de espaço. Se não for possível confirmar que é uma instalação nova, mantenha os arquivos na TV e compartilhe o relatório de diagnóstico.

Se o download dos ícones no computador estiver lento, escolha “Pular os ícones restantes” para continuar.

No instalador para computador, após verificar a conexão, escolha **Continuar configuração** para manter a mesma conexão e edição. O assistente explica o estado de uma instalação anterior; os resultados técnicos ficam em **Detalhes**. Se uma operação anterior precisar de recuperação, use primeiro a ação de recuperação oferecida. A configuração verifica as versões instaladas e pede confirmação antes de alterações. As solicitações de reinicialização salvas são verificadas novamente; o assistente só pede para reiniciar quando a limpeza atual exige isso.

Se a instalação do Root oferecer a substituição da integração atual do Home, confirme apenas se quiser restaurar o LG Home e continuar. Se recusar, o Home atual continua em uso.

Na instalação Root, o instalador usa automaticamente armazenamento temporário interno verificado quando necessário; não é preciso um dispositivo USB e, se a verificação do armazenamento falhar, mantenha os dados de recuperação e salve um relatório de diagnóstico.

<a id="candidato-não-publicado-instalar-root-pelo-homebrew"></a>

### Se o CYTV Installer já estiver aberto na TV

Escolha **Instalar e ativar** e confirme uma vez. O instalador configura o Root Home, o Root Updater e o System Updater juntos. O botão Home abrirá o Root Home, a menos que a parada de emergência esteja ativa. Se o instalador indicar um computador para configurar o Root, continue nele. Se oferecer No-root, use o instalador para computador ou Android.

Ao escolher Ribbon no No-root ou na edição padrão do Root Home, você verá seu papel de parede e os cartões na inicialização. Em um aplicativo de tela cheia ou em uma entrada HDMI, pressione Home para mostrar os cartões sobre a imagem. Voltar oculta a faixa e retorna à mesma tela. Para mover um cartão na própria faixa, mantenha OK pressionado sobre ele até que as setas apareçam. Solte OK e mova o cartão com a seta para a esquerda ou para a direita. Pressione OK para salvar ou Voltar para cancelar.

Após a instalação, o Root Home abre **Configurar a TV**. Escolha um tema integrado em **Temas**. Abra **Alterar as configurações da LG**, marque as opções de anúncios e recomendações e selecione **Aplicar as configurações selecionadas**. Confira o resultado de cada opção. Para recuperar os valores originais salvos, marque as opções e selecione **Restaurar as configurações selecionadas**. Selecione **Abrir Home** para entrar na tela inicial. Para voltar mais tarde, abra **Configurações → Avançado → Configurar a TV**.

Se o instalador informar um problema, siga a instrução da tela. Salve o relatório de diagnóstico para guardar uma cópia na TV. Abra o relatório salvo no instalador ou na recuperação do bloco para lê-lo ou escanear o QR code com o celular. A lista mostra as verificações concluídas, a etapa atual e as falhas. Escaneie o código QR para baixar o relatório JSON ou abrir o rascunho preenchido no GitHub. Descreva o problema antes de enviar.

Se remover apenas o CYTV Root Setup, o Root Home continuará funcionando. Mantenha o instalador para acessar a recuperação e a desinstalação completa pela TV.

Para desinstalar na TV, abra **Configurações → Avançado → Recuperação do Clean Your TV** no Root Home e confirme a remoção completa. Se for solicitado um reinício completo, reinicie a TV, abra o Clean Your TV novamente e continue a remoção. Depois da verificação, também é possível remover o bloco do instalador na tela de resultado.

### Home Chooser (opcional, Root)

Se o instalador da TV exigir o Home Chooser, instale e abra o aplicativo antes de instalar o Home. Se o Clean Your TV já controlar o botão Home, restaure primeiro o LG Home no Clean Your TV. Depois escolha o iniciador no Home Chooser.

Se o Home Chooser estiver instalado, o **CYTV Root Setup** deixa o controle do botão Home com ele. Antes de instalar, selecione LG Home no Home Chooser e volte ao Setup. Após a instalação, selecione Clean Your TV Home no Home Chooser. Caso contrário, o **Clean Your TV** controla o botão.

**Computador ou Android**

Se o [Home Chooser](https://github.com/webosbrew/home-chooser) estiver instalado pelo Homebrew Channel, a configuração do Root mostra uma etapa extra: **Como o botão Home deve funcionar?** Sem o Home Chooser essa etapa não aparece.

Na instalação padrão do Root pelo computador, as duas opções instalam o Overlay para o Ribbon. Se o Clean Your TV controla o botão Home, escolha Ribbon nas configurações. Não é preciso usar o Home Chooser.

- **CYTV substitui o Home** (padrão): o Clean Your TV controla o botão Home com **Alterar Home**.
- **Home Chooser substitui o Home**: o Home Chooser gerencia o botão Home e **Alterar Home** permanece desativado.

Depois de instalar o Home Chooser, abra-o uma vez. Antes da instalação, o **LG Home** precisa estar selecionado no Home Chooser; caso contrário, a configuração para até você selecioná-lo. Depois da instalação, abra o Home Chooser e selecione **Clean Your TV Home**.

O instalador no computador verifica sua escolha automaticamente. Selecione **Mais tarde** para concluir sem testar o botão Home. Nesse modo, o controle do botão Home fica oculto nas configurações.

**Antes de remover o Clean Your TV, selecione o LG Home no Home Chooser.**

## 5. Confira o controle remoto

1. Abra outro app na TV e pressione **Home** brevemente. Clean Your TV deve abrir. Informe ao assistente o que você viu; pule a verificação se não a realizou.
2. Confira setas, OK, Voltar, volume e som.

<a id="uso-e-recuperação"></a>

## 6. Uso e recuperação

Se após a recuperação do No-root ainda for preciso configurar as atualizações e a reversão, execute `cytv enable-system-updates` no computador. Selecione a mesma conexão SSH root salva e confirme. Não reinstale o Home.

Ao confirmar a remoção de um papel de parede pessoal, você também exclui o arquivo correspondente da biblioteca de papéis de parede da TV.

Durante a recuperação, confira separadamente o destino do botão Home, o estado verificado dos pacotes e a etapa pendente. Se faltar uma verificação, mantenha a conexão salva e siga a próxima etapa indicada. O relatório de diagnóstico inclui os mesmos dados.

Na grade do Home, gire a roda do Magic Remote para navegar por linhas. Quando a rolagem parar, aponte para um bloco visível para iniciar o próximo giro a partir da linha dele; apenas apontar não rola a grade. No Ribbon, a roda percorre a faixa.

Se a TV não conseguir identificar qual solicitação do Root foi concluída, saia do instalador. Se uma instalação anterior estiver pendente, abra as opções de recuperação da conexão salva da TV.

Execute `cytv status --read-only` com a conexão salva. Digite a senha SSH se solicitado. O perfil e os registros de recuperação não mudam. Se houver a opção de concluir com LG Home, escolha-a para manter o controle de Home desativado. Caso contrário, guarde os registros e não repita a instalação.

Para migrar o ambiente de inicialização da Root existente, desative **Change Home** e execute `cytv migrate-root-startup --edition root` usando a conexão Root SSH salva. O aplicativo e as preferências são preservados. A migração para se uma remoção anterior já alterou a instalação. Ao concluir, ative Change Home e escolha as fontes de inicialização nas configurações Home.

Para fixar uma entrada HDMI, selecione-a em **+ / Adicionar aplicativo**. Pressione OK para mudar para a entrada. Mantenha OK pressionado para mover ou ocultar o bloco.

Em **+ / Adicionar aplicativo**, pressione ← em uma linha para acessar os filtros. Use ← ou → para escolher **Todos**, **Ocultos** ou **Entradas HDMI** e ↓ para voltar à lista. Para adicionar vários blocos, pressione → em uma linha, escolha **Selecionar vários** e marque os itens com OK. A seleção é mantida ao trocar de filtro. Pressione → e confirme **Adicionar (N)** ou pressione Voltar para cancelar.

Na edição Root, se a TV detectar uma fonte conectada sem imagem, a entrada mostra **Sem sinal**. Você ainda pode abrir a entrada com OK.

Setas selecionam; OK abre; segure OK para reorganizar. Um toque em Voltar mantém a navegação e a confirmação de saída do aplicativo. Home abre o lançador com o controle ativo.

Para editar com toques curtos, abra **Configurações do Home → Blocos e grade → Editar blocos**. Pressione OK para selecionar um bloco, mova-o com as setas e pressione OK para soltá-lo. Voltar cancela o movimento ou encerra a edição.

Se o controle remoto se desconectar por um tempo, mantenha o controle da tecla Home ativado. Ele voltará a funcionar quando a TV reconhecer o controle remoto novamente.

**Pressione Home três vezes em dois segundos**, soltando entre os toques. Isso restaura LG Home e interrompe o controle sem apagar preferências.

No-root: Para reiniciar o controle de Home, abra Home Helper, escolha Iniciar Helper e confirme. Sua tela Home escolhida será mantida. Root: ative **Alterar Home** nas configurações do Home para retomar. **Abrir o LG Home uma vez** abre LG Home uma vez sem mudar o destino de Home. Para restaurar LG Home como destino permanente, desative **Alterar Home**. Nunca execute os dois controladores juntos. Se a falha voltar, mantenha LG Home ativo. Se a TV mostrar **Restaurar o LG Home**, essa ação define o LG Home como tela padrão.

Se o Home Helper estiver parado, você também pode selecionar **Iniciar Helper** nas configurações da tela Home ou da proteção de tela. O painel verifica se o Helper está em execução. O status do controle do botão Home ainda pode estar indisponível.

Nas TVs em que o LG Home abre como um painel, ativar ou desativar **Change Home** no Root pode reiniciar brevemente a interface da TV. Após uma reinicialização ou falha, abra o Clean Your TV e ative **Change Home** novamente para retomar o controle. O LG Home continua disponível.

Para liberar espaço após voltar a uma versão anterior do Home, abra **Configurações → Temas**, selecione **Remover** ao lado do tema baixado indisponível e confirme.

## Precisa de ajuda?

No instalador do computador, pressione **Ctrl+F** (**⌘F** no Mac) para procurar uma palavra ou um código de erro nos detalhes da operação. Enter vai para o próximo resultado, Shift+Enter para o anterior. Esc limpa a busca.

Se o primeiro acesso ao Developer Mode foi interrompido durante a remoção do No-root, abra as opções de recuperação no mesmo computador e selecione a mesma TV salva. Se solicitado, ative o Key Server e digite o código exibido na TV. Se aparecer `ssh-key-file`, verifique o acesso à chave local original e mantenha o perfil.

Se a instalação do No-root parar com um aviso sobre o Ribbon, mantenha a instalação atual ou use um instalador com uma versão mais recente do Home. Para reinstalar a mesma versão, primeiro conclua a desinstalação do CYTV. Isso apaga suas preferências do CYTV e o pareamento.

Se aparecer `ssh-identity-changed`, pare e verifique a chave SSH da TV. [Recuperação após mudança da chave SSH](../RECOVERY.md#ssh-identity-changed)

Após redefinir sua TV No-root para os padrões de fábrica, escolha **Reconectar após a redefinição de fábrica** quando a chave mudar. Siga as instruções na sua rede doméstica confiável. O perfil anterior e o registro de remoção são preservados.

Se a instalação no computador ficar incompleta, selecione **Revisar opções de recuperação** na tela de resultados. Na pergunta **Verificar opções de recuperação?**, escolha **Continuar**. O assistente usa a mesma conexão salva com a TV. No No-root, se o resultado dos pacotes ainda for desconhecido e **Verificar status da TV** estiver disponível, use esse botão primeiro. Confirme a alteração oferecida separadamente. Se a instalação continuar bloqueada, preserve a conexão salva e os dados de recuperação.

Se o instalador do No-root indicar que a TV está em espera, ligue-a com o controle remoto e aguarde a tela inicial. Selecione **Revisar opções de recuperação** e confirme **Concluir a configuração do No-root?** se essa opção aparecer. Os pacotes já instalados serão reutilizados.

Se o No-root oferecer **Repetir a verificação de armazenamento**, selecione essa opção para repetir a verificação de somente leitura na mesma TV. Confirme a instalação separadamente após uma verificação bem-sucedida. Se houver uma operação pendente, escolha **Revisar opções de recuperação**.

No diagnóstico do botão Home para No-root no computador ou no Android, escolha o toque normal em Home ou a situação que deseja registrar: Home durante a TV ao vivo, Voltar ao sair de um app, o primeiro toque em Home após o modo de espera ou áudio com Home em tela cheia. Prepare a tela inicial e aguarde a instrução antes de usar o controle. Indique o que viu e ouviu e salve o relatório.

Se o instalador de desktop verificar os pacotes, mas o botão Home não abrir o Clean Your TV, escolha **Diagnóstico do botão Home** para No-root ou **Verificar status da TV** para Root na tela de resultados. O No-root mostra o resultado já registrado. Use **Salvar relatório de diagnóstico** para guardar uma cópia.

Para guardar uma cópia no computador, escolha **Salvar relatório de diagnóstico…** na tela de resultados. Se precisar de ajuda, selecione **Relatar um problema**, revise o rascunho e escolha **Copiar rascunho** e **Abrir formulário**. Cole o texto do rascunho em **What is visible now?**. Se tiver salvo o arquivo JSON, anexe-o em **Saved diagnostic report**.

Ao pedir ajuda, informe a operação, a etapa e a última verificação bem-sucedida que aparecem na tela de resultados. Se você executou o Doctor depois que a instalação parou, a tela mostra o resultado desse diagnóstico. O rascunho lista a falha anterior da instalação separadamente.

Se a TV rejeitar `codecache` durante a [limpeza do WAM](../WAM-CLEANUP.md) com Root, o instalador poderá pedir uma confirmação separada para limpar apenas `cache`. A opção padrão é **Não**. Confira o espaço livre em `/var/lib` antes de tentar instalar novamente.

**No-root · Restauração da fonte não confirmada**

A TV ainda lista o aplicativo removido Clean Your TV como fonte. Use o controle remoto para selecionar uma entrada HDMI conectada ou TV ao vivo e tente voltar ao LG Home novamente.

[Relatar problema](../FEEDBACK.md) · [Recuperação — inglês](../RECOVERY.md) · [Atualizar ou remover — inglês](../MAINTENANCE.md) · [Outros idiomas](../LANGUAGES.md)

### Remoção simples

Se a instalação do Root Beta for interrompida, mantenha a conexão Root salva e escolha No-root via Root SSH para a mesma TV. O instalador seleciona a recuperação ao reconhecer a interrupção. Salve as preferências antes de confirmar a remoção. Depois de uma reinicialização solicitada, escolha a mesma conexão. O instalador remove automaticamente os arquivos IPK verificados.

Escolha **Desinstalar Clean Your TV** em Manutenção usando a mesma conexão salva. Confirme uma vez. Os apps e arquivos conhecidos do projeto presentes são removidos; os ausentes são ignorados, inclusive após instalação parcial.

Se a instalação Root oferecer a recuperação de uma remoção anterior do No-root e o SSH do Developer Mode estiver indisponível, escolha **Desinstalar Clean Your TV** com a conexão Root salva e confirme a remoção completa. Depois da verificação, inicie a instalação Root separadamente.

Quando solicitado, desconecte a TV da tomada, reconecte, aguarde a rede voltar. Espera ou Quick Start não é reinicialização completa; CYTV não reinicia a TV automaticamente. Se a limpeza exigir acesso Root, use a conexão Root existente com a mesma TV. Sem esse acesso, a limpeza fica incompleta. Se a TV estiver ocupada, aguarde e tente novamente. O sucesso só aparece após verificar a limpeza final. Preserve as chaves e os relatórios originais. Continuam válidos os controles de emergência e o consentimento para compartilhar.

Se o instalador no computador estiver aguardando a TV, escolha **Continuar a remoção** quando a opção aparecer. Escolha **Cancelar** para parar de aguardar ou **Tentar novamente** para verificar a conexão manualmente.

Se **Voltar ao LG Home** aparecer na tela de remoção, selecione essa opção. Quando o instalador verificar a restauração, escolha **Continuar a remoção**. Voltar ao LG Home diretamente pelo menu de manutenção mantém os aplicativos instalados.

Se nessa etapa o instalador No-root no computador oferecer um novo pareamento, prossiga e use o controle remoto para aceitar a solicitação do CYTV na TV.

Se o instalador não conseguir verificar a remoção, a limpeza final, os controles da TV ou o resultado da operação de pacotes, ou informar que os caminhos do projeto mudaram, escolha **Revisar opções de recuperação** com a conexão original salva. Confirme a continuação separadamente se o instalador oferecer essa opção. Se a recuperação da instalação No-root oferecer **Verificar status da TV**, escolha essa opção e preserve os dados de recuperação.

Se o instalador não conseguir verificar a reinicialização completa solicitada, salve e anexe o relatório de diagnóstico. Mantenha a conexão salva e os dados de recuperação. Não repita os ciclos de energia nem apague manualmente a operação pendente.

Quando o instalador no computador mostrar **A remoção de Clean Your TV foi verificada.**, escolha **Fechar** para terminar ou **Configurar minha TV** para iniciar uma nova instalação na mesma TV, com a mesma edição e conexão.

Se a configuração do Root parar após a remoção, escolha **Revisar opções de recuperação** com a mesma conexão salva. Se aparecer a opção de remover as duas edições por completo, confirme apenas se quiser recomeçar. Aguarde a verificação antes de iniciar uma nova configuração.

**Reinstalar o Root:** Escolha **Configurar minha TV → Root** com a conexão salva e confirme **Reinstalar Root?**. O instalador restaura o LG Home e remove completamente o Clean Your TV, incluindo seus atualizadores, Home Helper e preferências salvas. Após verificar a remoção, instala e ativa os pacotes e o ambiente Root incluídos nesse instalador. Os outros apps da TV e o acesso root/SSH existente são preservados.

Se a conexão SSH cair durante a remoção, deixe o instalador aberto no computador. Ele tentará se reconectar à mesma TV e verificar o que ainda precisa ser removido. Assim que o instalador confirmar a remoção completa, a reinstalação continuará automaticamente.

Se o instalador ainda não conseguir confirmar a remoção, pare. Mantenha a conexão salva e os dados de recuperação. Use **Revisar opções de recuperação** para conferir a próxima etapa antes de confirmar a continuação da remoção. No mesmo instalador, **Continuar a reinstalação do Root** pode retomar a remoção imediatamente. Após a verificação da remoção, escolha **Continuar a instalação do Root**. **Desinstalar Clean Your TV** sozinho nunca inicia outra instalação. Na reinstalação, sua opção atual para o botão Home já vem selecionada.

Se o instalador pedir que você restaure o LG Home primeiro, escolha **Manutenção → Voltar ao LG Home** com a mesma conexão Root. Aguarde a confirmação e reinicie a instalação.

Se o assistente pedir uma reinicialização completa durante a limpeza, tire a TV da tomada, conecte-a novamente e ligue-a. Depois que iniciar, escolha **Já reiniciei a TV — verificar e continuar**.

### Alterar configurações da LG e concluir a recuperação do Root

No instalador para computador, abra **Manutenção → Avançado → Ajustar as configurações da LG (Debloat)** com a conexão salva da TV. Selecione as configurações que quer alterar, escolha **Aplicar configurações selecionadas** e confira os resultados. Se houver uma operação pendente, escolha primeiro **Revisar opções de recuperação** com a conexão original salva.

- [Retomar a configuração do Root interrompida na LG C3](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Use o instalador do computador com o qual você iniciou a configuração.
- [Atualização do Root interrompida](../RECOVERY.md#interrupted-standalone-root-update)
- [Reversão interrompida após a recuperação pelo computador](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="python-opcional-para-root"></a>
<a id="testes-em-hardware-e-limites"></a>
<a id="bloqueio-de-firmware-lg-no-120"></a>
<a id="novidades-da-130-recuperação-guiada-no-computador"></a>
<a id="novidades-da-130--12"></a>
<a id="candidato-não-publicado-recuperação-de-som-hdmi-root"></a>
<a id="temas-154"></a>
<a id="categorias-de-configurações-candidato-não-publicado"></a>
<a id="resolução-gráfica-automática-candidato"></a>
<a id="atualização-e-remoção"></a>
<a id="ajuda-e-outras-instruções"></a>
<a id="temas"></a>
<a id="categorias-de-configurações-154"></a>
<a id="resolução-gráfica-automática-160"></a>
<a id="espaço-de-armazenamento"></a>

Referências detalhadas em inglês: [requisitos](../COMPATIBILITY.md) · [controles](../CONTROLS.md) · [temas](../THEMES.md) · [atualizações](../UPDATES.md).

<a id="candidato-unreleased-nodejs-antigo-na-tv"></a>
<a id="nodejs-antigo-na-tv-publicado-na-v1120"></a>
<a id="remoção-simples-v1110"></a>

## Configurações

Quando não há uma preferência salva, o protetor de tela fica ativado por padrão. Para desativá-lo, abra **Configurações do Home → Protetor de tela**.

Em **Configurações → Blocos e grade**, ative **Ordenar por frequência de uso**. A ordem do dock é preservada. Segure OK para mover ou ocultar um bloco na ordem manual. Desative a opção para voltar à ordem manual. A opção também fica no fim das configurações do instalador cytv.

Use ↑ ↓ para escolher uma categoria e → ou OK para entrar. ← volta às categorias; Voltar retorna primeiro a elas e depois fecha as configurações. Ao retornar a uma seção, o foco volta ao último controle disponível. Em Colunas, as setas seguem a grade de três colunas. Em Idioma, o foco entra no idioma selecionado.

Em **Temas**, pressione a seta para a direita para acessar os temas instalados. Pressione OK em um cartão para aplicar o tema. Em **Adicionar tema**, você pode receber um tema do computador ou inserir o ID.

Na **Galeria de temas**, uma seta entre versões indica que há uma atualização disponível. Antes de remover uma cópia do Minimal, confira a versão e a origem. O **Original** é de @invrnt e o **Fork** é de @razdva122.

Em **Configurações → Botão Home → Formato da hora**, escolha **Automático (região da TV)**, **12 horas** ou **24 horas**.

**Configurações → Relatar um erro → Abrir formulário no GitHub**

Leia o código QR para abrir o formulário no celular. As duas opções preenchem os dados disponíveis da TV, firmware, SDK do webOS, edição, Home, Helper, tema e idioma. Confira os dados e descreva o problema e os passos para reproduzi-lo antes de enviar.

Na edição No-root, abra **Configurações → Botão Home → Manter HDMI ou TV ao vivo ao sair do modo de espera**.

Se a TV sair do modo de espera exibindo um console, a TV ao vivo ou outra entrada, essa tela permanece aberta. O botão Home funciona como de costume. A opção vem desativada por padrão.

Se No-root não conseguir ler o estado de Home, escolha Tentar novamente. Um controle indisponível não significa que Home esteja desativado. Em Papéis de parede, envie uma imagem do telefone ou CYTV; qualidade e escurecimento aparecem quando há um papel de parede disponível. A remoção de um papel de parede pessoal pede confirmação; Cancelar o mantém.

## Clima

Abra Configurações → Clima, abaixo de Papéis de parede. Ative o clima e abra Cidade para pesquisar e selecionar a região e o país corretos, ou escolha Automático para uma cidade aproximada pela conexão. Uma VPN pode alterar o resultado; se a cidade não aparecer ou estiver errada, use a busca manual. A cidade detectada ou escolhida aparece nas configurações. Escolha °C / m/s ou °F / mph e um formato disponível: compacto, atual, detalhado ou quatro dias. A prévia segue o tema; Exemplo indica dados ilustrativos. Liquid Glass aceita apenas o formato compacto. Ribbon e Atmosphere não exibem clima. Desativar interrompe as solicitações e oculta cidade, unidades e formato; a seleção de fonte continua disponível. Em uma falha, dados recentes podem permanecer por algum tempo; depois o clima fica oculto até atualizar.

Escolha a fonte da previsão: Auto, MET Norway ou Open-Meteo. Auto começa com MET Norway, tenta Open-Meteo uma vez em caso de falha e depois reutiliza a última fonte bem-sucedida e seu cache. A seleção manual nunca muda de fonte automaticamente. Novas configurações usam Auto; as salvas sem fonte mantêm Open-Meteo. A fonte real aparece nos ajustes. A disponibilidade depende da rede. O aplicativo consulta o MET no máximo uma vez a cada três horas; o cache expira após seis horas. Campos ausentes ficam ocultos: MET não fornece sensação térmica nem probabilidade de precipitação. Os intervalos diários resumem pontos de previsão, não extremos medidos.

As coordenadas vão para api.met.no ou api.open-meteo.com; as buscas de cidades, para geocoding-api.open-meteo.com. A localização automática opcional envia seu IP público a get.geojs.io. As conexões usam HTTPS; não é necessária chave de API. Local, fonte e cache ficam na TV. Fontes de dados inclui termos e créditos, como o Instituto Meteorológico Norueguês (MET Norway, CC BY 4.0).

O botão Fontes de dados no título Clima abre informações sobre os serviços e as licenças.

## Papel de parede do iPhone

Abra Configurações → Papéis de parede → Enviar um papel de parede pessoal → Enviar do telefone e leia o código. Escolha JPG, PNG ou HEIC/HEIF, recorte, confirme o limite de qualidade e envie. Escolha Aplicar na TV. Safari usa suporte HEIC nativo; Chrome, Firefox e outros navegadores modernos usam o decodificador local incluído quando necessário. A conversão ocorre no telefone, sem serviço externo. Cancelar ou escolher outro arquivo interrompe a conversão. Entrada: 32 MiB e 50 milhões de pixels; saída: até 1080p e 2 MiB. Se falhar, tente outra foto ou JPG/PNG. É para a página do telefone, não o app Mac.

## Configure seu Clean Your TV

Antes de escolher um tema, use **Debloat** para selecionar quais opções de anúncios, recomendações, privacidade e notificações da LG você quer alterar. Confira cada resultado. Se o instalador não conseguir ler o valor original, não poderá salvá-lo para reversão automática. Escolha **Pular Debloat** para manter as configurações atuais.

Se a TV recusar uma alteração, siga as [instruções de privacidade para o seu modelo usando o controle remoto (em inglês)](../PRIVACY.md).

As duas edições podem desativar as transmissões promocionais da LG quando a TV oferece essa configuração.

Em Privacidade, você pode desativar separadamente o envio de registros de depuração e de falhas à LG. Se o valor original não puder ser lido, a configuração será ignorada. No modo No-root, o firmware pode recusar a alteração. Algumas TVs reativam o envio de registros de depuração ao ligar. Confira a configuração depois de reiniciar.

Para desfazer apenas uma alteração, abra o Debloat em Manutenção com a mesma conexão salva da TV. Escolha uma configuração, confira o valor original e confirme. Nas TVs compatíveis, desative o início automático do LG Channels em Todas as configurações → Geral → Canais → Iniciar LG Channels automaticamente.

Na edição Root, abra Manutenção → Debloat → Bloqueio de domínios de publicidade e rastreamento. Ative para bloquear os domínios selecionados nesta TV. Desative para restaurar o arquivo hosts original. Alguns aplicativos ainda podem mostrar anúncios. Confira a opção após atualizar o Root.

Durante a desinstalação, você pode restaurar os valores originais salvos pelo Debloat. Se pular a restauração, a desinstalação continua sem alterar esses ajustes.

Após a instalação bem-sucedida, escolha Classic, Liquid Glass ou Ribbon e ative ou desative o clima. Ribbon não oferece clima; Liquid Glass usa o formato compacto. A cidade é estimada pela conexão e pode ser alterada na Home.

No-root com Developer Mode oferece renovação automática; continue verificando o temporizador oficial. Nas novas instalações do No-root por um acesso SSH root existente, a aba Developer Mode fica oculta. Root permite bloquear atualizações de firmware LG pelo Homebrew Channel, incluindo as de segurança; é preciso reiniciar a TV de verdade pelo Homebrew Channel. As atualizações CYTV são separadas.

Manter configurações atuais pula a personalização. O interruptor mostra o estado atual da função do modo. Configurações não alteradas são mantidas. Reinstalar Root continua removendo preferências CYTV conforme descrito acima. Confira a aparência na TV e opções não confirmadas na Home antes de tentar novamente.

## Atualizações em uma TV com root

Se o Root mostrar apenas **Atualizações de software → Recuperação**, abra essa opção para consultar o estado e as opções de recuperação. Nesse caso, não é possível atualizar pela TV.

Se o System Updater com atualização própria estiver configurado, use **Atualizações de software → Abrir a central de atualizações → Atualizar tudo** para Root ou No-root em uma TV com root. Mantenha a TV ligada até terminar. Para reparar somente o atualizador, abra o Home e escolha **Atualizações de software → Abrir a central de atualizações → Recuperação → Reinstalar System Updater**; o Home e suas configurações serão preservados. No-root sem acesso root continua usando a instalação pelo computador. Para atualizar o No-root com o Ribbon, use essa atualização completa ou o instalador no computador. Uma versão antiga do Home Updater independente pode informar que a atualização assinada está indisponível.

- Se o instalador mostrou **Root (experimental)**, pule as atualizações pela TV e a configuração do System Updater. Para mudar de versão, é preciso reinstalar pelo computador. Só confirme **Reinstalar Root?** se aceitar perder as configurações do CYTV.
- Na instalação padrão do Root, só use **Atualizar tudo** se o botão estiver ativo e a lista incluir **Ambiente de controle do Home**.
- O antigo **Atualizador Root** independente atualiza apenas o Home. Para atualizar toda a instalação padrão do Root, [configure o System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer) e depois selecione **Atualizar o Root neste computador**.
- Use a conexão Root salva no instalador atual. Para manter as configurações, escolha atualizar em vez de reinstalar. Cancele a solicitação de remoção pendente somente se quiser manter o Home.

Se não souber qual instalação você tem, se a atualização não estiver disponível ou se houver uma recuperação pendente, pare. No computador, escolha **Manutenção → Verificar status da TV** e use a conexão salva.
