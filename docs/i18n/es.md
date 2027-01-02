# Clean Your TV — guía de uso

Clean Your TV ofrece una pantalla de inicio personal para tu LG webOS: tus aplicaciones en tu orden, sin filas patrocinadas en este menú. Instálalo desde un ordenador o teléfono Android; después puedes apagar el ordenador.

## 1. Descarga el instalador

Pulsa la imagen de tu dispositivo. Los botones descargan la última versión publicada. En Mac, elige Apple Silicon (M1 o posterior) o Intel; consulta menú Apple → Acerca de este Mac.

[![Descargar — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Descargar — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Descargar — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Descargar — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Descargar — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup requiere webOS 4.0 o posterior. En versiones anteriores, usa el instalador para ordenador.

Si [Homebrew Channel](../../README.md#install-with-homebrew-channel) muestra ambos instaladores, elige **CYTV Root Setup** solo si el televisor tiene acceso root. Con Developer Mode sin root, abre **CYTV No-root Setup**. Acepta añadir el catálogo. En una instalación nueva, sigue la lista de Setup. Instala CYTV Home, luego CYTV Overlay si figura en la lista y, por último, CYTV Helper. Vuelve a Setup tras cada instalación. Cuando veas 3/3 (2/2 sin Overlay), abre Helper y acepta el emparejamiento de LG.

Si de los tres componentes solo falta Overlay y Setup ofrece instalarlo, instálalo desde el mismo catálogo. Si ya tienes una instalación de dos componentes, conserva Home y Helper. No añadas Overlay manualmente. Si Setup ofrece una migración, sigue las instrucciones para comprobar en el ordenador si es posible.

Si Setup no puede comprobar el estado del Helper anterior, asegúrate de que esté detenido y selecciona **Check again**.

Si **CYTV Root Setup** muestra «**Acceso a Homebrew denegado**» en la comprobación inicial, la instalación de los paquetes aún no ha comenzado. En webOS 11 o posterior, actualiza Homebrew Channel a la versión 0.8.0 o posterior si es necesario. En Root Setup, selecciona **Consultar estado**. Si se sigue denegando el acceso, usa el instalador para ordenador o Android.

Si se interrumpe la instalación en **CYTV Root Setup**, vuelve a abrir la aplicación y selecciona **Consultar estado**. Si aparece **Continuar operación original**, selecciona esa opción en lugar de empezar de nuevo.

<a id="elegir-edición"></a>

<a id="requisitos"></a>

## 2. Elegir edición

Enciende el TV y conéctalo a la misma red doméstica que el ordenador o teléfono. Permite a CYTV acceder a la red local cuando lo solicite.

- **No-root** — si no tienes acceso root. Prepara Developer Mode siguiendo los pasos de abajo.
- **Root** — si ya tienes acceso root por SSH. El instalador no obtiene root. No actives Developer Mode en ese TV; conserva el acceso SSH y los datos de recuperación.

Elige Root. El instalador selecciona el paquete compatible automáticamente. Si no hay actualizaciones automáticas, revisa las limitaciones antes de confirmar.

Si el instalador ofrece **No-root**, puedes continuar con tu conexión SSH root actual. Esta opción no requiere Developer Mode.

[Guía de instalación detallada](../INSTALL.md) · [Compatibilidad](../COMPATIBILITY.md)

### Configurar Developer Mode (No-root)

Developer Mode permite a CYTV instalar apps en un TV sin root.

1. En el TV, abre LG Apps, busca Developer Mode e instálalo.
2. Abre Developer Mode e inicia sesión con tu cuenta LG Developer. Si necesitas una, créala en [LG Developer](https://webostv.developer.lge.com).
3. Activa Dev Mode Status. El TV se reiniciará. Después, abre Developer Mode de nuevo.
4. Activa Key Server y deja Developer Mode abierto. Introduce su IP Address como dirección del TV en CYTV.
5. Introduce la Passphrase: los seis caracteres que muestra Developer Mode en el TV. Respeta mayúsculas y minúsculas.

Usa el código del TV, no la contraseña de tu cuenta LG. Si no aparece el código, activa Key Server.

El emparejamiento es un paso aparte: cuando el TV lo pida, acepta CYTV con el mando. Si el TV rechaza la solicitud, confirma en CYTV que quieres reintentar con el mismo televisor.

Si se rechaza la conexión con el control remoto del TV, deja el televisor encendido y comprueba desde el ordenador el acceso al puerto TCP 3001. Luego elige **Intentar de nuevo** en el instalador de escritorio.

Si en la primera instalación de No-root aparece un aviso de que no se pudieron leer las entradas HDMI, puedes continuar con las aplicaciones detectadas.

Mantén Developer Mode activo: antes de que termine el tiempo, ábrelo y pulsa EXTEND con el TV conectado a Internet. Si caduca, LG puede eliminar estas apps.

<a id="instalación-e-idioma"></a>

## 3. Abre el instalador

- **Windows x64:** descarga `cytv-windows-x64-desktop.zip`, elige **Extraer todo** en el Explorador y abre `cytv-desktop/cytv-desktop.exe`. Conserva la carpeta `_internal` a su lado.
- **macOS 13+:** extrae `cytv-macos-arm64.zip` para Apple Silicon o `cytv-macos-x64.zip` para Intel, mueve `cytv.app` a Aplicaciones y ábrela. Permite el acceso a la red local. Si se bloquea una descarga de confianza, usa Privacidad y seguridad → Abrir igualmente; no desactives Gatekeeper.
- **Linux x64:** en Ubuntu 22.04+, Debian 12+ o Mint 21+, instala `cytv-linux-x64.deb` con el gestor gráfico de paquetes y abre Clean Your TV desde el menú de aplicaciones. Las bibliotecas pueden requerir Internet. No hay paquete Linux ARM.

**Android ARM64:** necesitas un teléfono ARM de 64 bits con Android 7+ y WebView/Chrome 108+. Abre el APK descargado y permite la instalación desde esa fuente si Android lo solicita. Abre CYTV; el idioma se elige arriba a la derecha. Actualiza sin desinstalar ni borrar datos.

El asistente de escritorio usa inicialmente el idioma del sistema y guarda una selección explícita. En el televisor, abre **Ajustes → Idioma** y elige un idioma o la opción automática del sistema. Las preferencias del instalador y del televisor son independientes. Consulta los códigos en el [índice de idiomas](../LANGUAGES.md).

## 4. Instala en el televisor

1. En el ordenador, elige **Configurar mi televisor** y selecciona tu TV en la lista. Si no aparece, introduce su dirección IP o elige **Búsqueda ampliada**, selecciona tu red doméstica y pulsa **Buscar en esta red**. La búsqueda contacta con otros dispositivos de esa red. En Android, busca el televisor en tu red y selecciónalo, o introduce su dirección IP.
2. Elige **No-root** o **Root** y comprueba el televisor seleccionado antes de continuar. Para No-root, sigue la guía de Developer Mode paso a paso. Si el televisor ya está preparado, puedes omitirla.
3. No-root: introduce el código de Developer Mode y acepta la solicitud en el TV. Root: usa tus credenciales SSH. Acepta una nueva identidad SSH solo para tu propio TV en una red de confianza. Si cambia una clave guardada, detente e investiga.
4. Sigue el asistente. Mantén el TV encendido, la misma red y CYTV abierto hasta que termine. No fuerces el cierre de la app Android.

El enlace con la estrella en la pantalla de resultados abre el proyecto en GitHub. Puedes cerrar el instalador sin abrir el enlace.

**Mantenimiento → Solo comprobar espacio**. Elige un TV vinculado con No-root (Developer Mode). Solo estimaciones. No se enviarán paquetes.

Home y Helper tienen una estimación de espacio conjunta. Solo los instaladores con un paquete de salvapantallas independiente ofrecen la opción de 1080p.

Si falta espacio para el paquete completo en la primera instalación de No-root con Developer Mode, CYTV puede mostrar dos estimaciones. Confirma solo si quieres vídeos 1080p e imágenes fijas sin los vídeos 4K incluidos. Enter cancela. Si se interrumpe la instalación, conserva la conexión guardada y los datos de recuperación. Solo se puede finalizar tras verificar todos los paquetes. Una interrupción puede requerir una desinstalación aparte. Solo se pueden quitar los paquetes verificados de esta instalación.

Si 1080p no está disponible, consulta el motivo debajo de la estimación de espacio. Si no se puede confirmar que sea una instalación nueva, conserva los archivos del televisor y comparte el informe de diagnóstico.

Si la descarga de iconos tarda, selecciona «Omitir los iconos restantes» en el ordenador para continuar.

En el instalador de escritorio, tras comprobar la conexión, elige **Continuar configuración** para conservar la misma conexión y edición. El asistente explica el estado de una instalación anterior; los resultados técnicos están en **Detalles**. Si una operación anterior necesita recuperación, usa primero la acción de recuperación ofrecida. Antes de realizar cambios se comprueban las versiones instaladas y se pide confirmación. Las solicitudes de reinicio guardadas se comprueban de nuevo; el asistente solo pide reiniciar cuando la limpieza actual lo requiere.

Si al instalar Root se te ofrece reemplazar la integración de Home actual, confirma solo si quieres restaurar LG Home y continuar. Si rechazas la oferta, se mantiene el Home actual.

En la instalación Root, el instalador usa automáticamente almacenamiento temporal interno verificado cuando es necesario; no hace falta una unidad USB y, si falla la comprobación del almacenamiento, conserva los datos de recuperación y guarda un informe de diagnóstico.

<a id="candidato-sin-publicar-instalar-root-mediante-homebrew"></a>

### Si ya tienes CYTV Installer abierto en el televisor

Elige **Instalar y activar** y confirma una vez. El instalador configura Root Home, Root Updater y System Updater juntos. El botón de inicio abrirá Root Home salvo que esté activada la parada de emergencia. Si el instalador te indica que uses un ordenador para instalar Root, continúa allí. Si te ofrece No-root, usa el instalador para ordenador o Android.

Si eliges Ribbon en No-root o en la edición estándar de Root Home, al iniciar verás tu fondo de pantalla y las tarjetas. En una aplicación a pantalla completa o en una entrada HDMI, pulsa Home para mostrar las tarjetas sobre la imagen. Atrás oculta la barra y te devuelve a la misma pantalla. Para mover una tarjeta sin salir de la barra, mantén pulsado OK sobre ella hasta que aparezcan las flechas. Suelta OK y mueve la tarjeta con la flecha izquierda o derecha. Pulsa OK para guardar o Atrás para cancelar.

Después de instalar, Root Home abre **Configurar el televisor**. Elige un tema integrado en **Temas**. Abre **Cambiar los ajustes de LG**, marca las opciones de anuncios y recomendaciones que quieres cambiar y elige **Aplicar los ajustes seleccionados**. Comprueba el resultado de cada opción. Para recuperar los valores originales guardados, marca las opciones y elige **Restaurar los ajustes seleccionados**. Elige **Abrir Home** para ir a la pantalla de inicio. Para volver más adelante, abre **Ajustes → Avanzado → Configurar el televisor**.

Si el instalador indica un problema, sigue el paso que se muestra en pantalla. Guarda el informe de diagnóstico para dejar una copia en el televisor. Abre el informe guardado en el instalador o en la recuperación de la aplicación para leerlo o escanear su código QR con el teléfono. La lista muestra las comprobaciones completadas, el paso actual y los errores. Escanea el código QR para descargar el informe JSON o abrir el borrador de GitHub con los datos. Describe el problema antes de enviarlo.

Si eliminas solo CYTV Root Setup, Root Home seguirá funcionando. Conserva el instalador para acceder a la recuperación y la desinstalación completa desde el televisor.

Para desinstalar desde el televisor, abre **Ajustes → Avanzado → Recuperación de Clean Your TV** en Root Home y confirma la desinstalación completa. Si se solicita un reinicio completo, reinicia el televisor, vuelve a abrir Clean Your TV y continúa. Tras verificar la desinstalación, puedes quitar también la ficha del instalador desde la pantalla de resultados.

### Home Chooser (opcional, Root)

Si el instalador del televisor requiere Home Chooser, instálalo y ábrelo antes de instalar Home. Si Clean Your TV ya controla el botón Home, restaura primero LG Home en Clean Your TV. Después elige el lanzador en Home Chooser.

Si Home Chooser está instalado, **CYTV Root Setup** le deja el control del botón Home. Antes de instalar, elige LG Home en Home Chooser y vuelve a Setup. Tras la instalación, selecciona Clean Your TV Home en Home Chooser. En caso contrario, lo controla **Clean Your TV**.

**Ordenador o Android**

Si [Home Chooser](https://github.com/webosbrew/home-chooser) está instalado desde Homebrew Channel, la configuración de Root muestra un paso adicional: **¿Cómo debe funcionar el botón Home?** Sin Home Chooser este paso no aparece.

En la instalación estándar de Root desde el ordenador, ambas opciones instalan Overlay para Ribbon. Si Clean Your TV controla el botón Home, elige Ribbon en los ajustes. No necesitas Home Chooser.

- **CYTV reemplaza Home** (predeterminado): Clean Your TV controla el botón Home con **Cambiar Home**.
- **Home Chooser reemplaza Home**: Home Chooser gestiona el botón Home y **Cambiar Home** permanece desactivado.

Después de instalar Home Chooser, ábrelo una vez. Antes de la instalación debe estar seleccionado **LG Home** en Home Chooser; si no, la configuración se detiene hasta que lo selecciones. Después de la instalación, abre Home Chooser y selecciona **Clean Your TV Home**.

El instalador del ordenador comprueba tu selección automáticamente. Elige **Más tarde** para terminar sin probar el botón Home. En este modo se oculta el interruptor de control de Home en los ajustes.

**Antes de quitar Clean Your TV, selecciona LG Home en Home Chooser.**

## 5. Comprueba el mando

1. Abre otra app del TV y pulsa brevemente **Home**. Debe abrirse Clean Your TV. Indica al asistente lo que viste; omite la prueba si no la hiciste.
2. Comprueba flechas, OK, Atrás, volumen y sonido.

<a id="uso-y-recuperación"></a>

## 6. Uso y recuperación

Si tras recuperar No-root aún debes configurar las actualizaciones y la reversión, ejecuta `cytv enable-system-updates` en el ordenador. Elige la misma conexión SSH de root guardada y confirma. No reinstales Home.

Al confirmar que quieres eliminar un fondo personal, también se borra el archivo correspondiente de la biblioteca de fondos del televisor.

Durante la recuperación, revisa por separado el destino del botón Inicio, el estado comprobado de los paquetes y el paso pendiente. Si falta una comprobación, conserva la conexión guardada y sigue el paso indicado. El informe de diagnóstico incluye los mismos datos.

En la cuadrícula de Home, gira la rueda del Magic Remote para moverte por filas. Cuando termine el desplazamiento, apunta a una ficha visible para iniciar el siguiente giro desde su fila; apuntar por sí solo no desplaza la cuadrícula. En Ribbon, la rueda recorre la tira.

Si el televisor no puede identificar qué solicitud de Root ha finalizado, sal del instalador. Si una instalación anterior quedó pendiente, abre las opciones de recuperación de la conexión guardada del televisor.

Ejecuta `cytv status --read-only` con la conexión guardada. Introduce la contraseña SSH si se solicita. El perfil y los datos de recuperación se conservan. Si puedes finalizar con LG Home, elige esa opción para mantener desactivado el control de Home. En caso contrario, conserva los datos y no repitas la instalación.

Para migrar el entorno de inicio de Root existente, desactiva **Change Home** y ejecuta `cytv migrate-root-startup --edition root` mediante la conexión Root SSH guardada. Se conservan la aplicación y las preferencias. La migración se detiene si una desinstalación anterior ya modificó la instalación. Al terminar, activa Change Home y elige las fuentes de inicio en los ajustes de Home.

Para fijar una entrada HDMI, selecciónala en **+ / Añadir aplicación**. Pulsa OK para cambiar a esa entrada. Mantén pulsado OK para mover u ocultar su mosaico.

En **+ / Añadir aplicación**, pulsa ← en una fila para ir a los filtros. Con ← o → elige **Todo**, **Ocultos** o **Entradas HDMI**. Pulsa ↓ para volver a la lista. Para añadir varios mosaicos, pulsa → en una fila, elige **Seleccionar varios** y marca los elementos con OK. La selección se mantiene al cambiar de filtro. Pulsa → y confirma **Añadir (N)** o pulsa Atrás para cancelar.

En la edición Root, si el televisor detecta una fuente conectada sin imagen, la entrada muestra **Sin señal**. Pulsa OK para abrirla igualmente.

Las flechas seleccionan y OK abre; mantén OK para reordenar. Una pulsación breve de Atrás conserva la navegación y confirmación de salida de cada aplicación. Home abre el lanzador mientras el control está activo.

Para editar con pulsaciones breves, abre **Ajustes de Home → Mosaicos y cuadrícula → Editar mosaicos**. Pulsa OK para seleccionar un mosaico, muévelo con las flechas y pulsa OK para colocarlo. Atrás cancela el movimiento o sale de la edición.

Si el mando se desconecta temporalmente, deja activado el control de Home. Se reanudará cuando el televisor vuelva a detectar el mando.

**Pulsa Home tres veces en dos segundos**, soltando entre pulsaciones. Se recupera LG Home y se detiene el control sin borrar preferencias.

No-root: Para reiniciar el control de Home, abre Home Helper, elige Iniciar Helper y confirma. Se conserva tu pantalla Home elegida. Root: activa **Cambiar Home** en los ajustes de Home para reanudar. **Abrir LG Home una vez** lo abre una vez sin cambiar el destino de Home. Para recuperar LG Home como destino permanente, desactiva **Cambiar Home**. No ejecutes ambos controladores a la vez. Si el fallo se repite, deja LG Home activo. Si el televisor muestra **Restaurar LG Home**, esa opción establece LG Home como pantalla predeterminada.

Si Home Helper está detenido, también puedes elegir **Iniciar Helper** en los ajustes de la pantalla Home o del protector de pantalla. El panel comprueba si Helper está en ejecución. El estado del control del botón Home todavía puede no estar disponible.

En los televisores donde LG Home se abre como un panel, activar o desactivar **Change Home** en Root puede reiniciar brevemente la interfaz del televisor. Tras un reinicio o fallo, abre Clean Your TV y vuelve a activar **Change Home** para reanudar el control. LG Home sigue disponible.

Para liberar espacio después de volver a una versión anterior de Home, abre **Ajustes → Temas**, pulsa **Eliminar** junto al tema descargado no disponible y confirma.

## ¿Necesitas ayuda?

En el instalador del ordenador, pulsa **Ctrl+F** (**⌘F** en Mac) para buscar una palabra o un código de error en los detalles de la operación. Pulsa Intro para ir a la siguiente coincidencia, Mayús+Intro para ir a la anterior y Esc para borrar la búsqueda.

Si el primer inicio de sesión en Developer Mode se interrumpió al desinstalar No-root, revisa las opciones de recuperación en el mismo ordenador para el mismo televisor guardado. Si se solicita, activa Key Server e introduce el código que muestra el televisor. Si aparece `ssh-key-file`, comprueba el acceso a la clave local original y conserva el perfil.

Si la instalación de No-root se detiene con un aviso sobre Ribbon, conserva la instalación actual o usa un instalador con una versión más reciente de Home. Para reinstalar la misma versión, primero desinstala CYTV por completo. Se borrarán tus preferencias de CYTV y el emparejamiento.

Si aparece `ssh-identity-changed`, detente y verifica la clave SSH del televisor. [Recuperación tras un cambio de clave SSH](../RECOVERY.md#ssh-identity-changed)

Tras restablecer tu televisor No-root de fábrica, elige **Volver a conectar tras el restablecimiento de fábrica** cuando cambie la clave. Sigue los pasos en tu red doméstica de confianza. Se conservan el perfil anterior y el registro de desinstalación.

Si la instalación en el ordenador queda sin terminar, en la pantalla de resultados elige **Revisar opciones de recuperación** y pulsa **Continuar** cuando aparezca **¿Comprobar las opciones de recuperación?**. El asistente usa la misma conexión guardada. En No-root, si se desconoce el resultado de los paquetes, elige primero **Ver estado del televisor** si aparece. Confirma por separado el cambio que se ofrezca. Si la instalación sigue bloqueada, conserva la conexión guardada y los datos de recuperación.

Si el instalador de No-root indica que el televisor está en espera, enciéndelo con el mando y espera a que aparezca la pantalla de inicio. Elige **Revisar opciones de recuperación** y confirma **¿Completar la configuración de No-root?** si aparece. Se usarán los paquetes ya instalados.

Si No-root ofrece **Repetir la comprobación de almacenamiento**, elige esa opción para repetir la comprobación de solo lectura en el mismo televisor. Confirma la instalación por separado cuando se complete la comprobación. Si el instalador detecta una operación pendiente, elige **Revisar opciones de recuperación**.

En el diagnóstico del botón Home de No-root en el ordenador o en Android, elige una pulsación normal de Home o el caso que quieres registrar: Home desde la TV en directo, Atrás al salir de una aplicación, la primera pulsación de Home tras el modo de espera o el audio con Home a pantalla completa. Prepara la pantalla inicial y espera las instrucciones antes de usar el mando. Indica qué viste y oíste y guarda el informe.

Si el instalador de escritorio verifica los paquetes pero el botón Home no abre Clean Your TV, elige **Diagnóstico del botón Home** para No-root o **Ver estado del televisor** para Root en la pantalla de resultados. No-root muestra el resultado ya registrado. Usa **Guardar informe de diagnóstico** para guardar una copia.

Para conservar una copia en el ordenador, pulsa **Guardar informe de diagnóstico…** en la pantalla de resultados. Si necesitas ayuda, elige **Informar de un problema** para revisar el borrador y luego **Copiar borrador** y **Abrir formulario**. Pega el texto del borrador en **What is visible now?**. Si has guardado el archivo JSON, adjúntalo en **Saved diagnostic report**.

Al pedir ayuda, indica la operación, la fase y la última comprobación superada que aparecen en la pantalla de resultados. Si ejecutaste Doctor después de que se detuviera la instalación, verás el resultado de ese diagnóstico. El borrador muestra por separado el fallo anterior de la instalación.

Si el televisor rechaza `codecache` durante la [limpieza de WAM](../WAM-CLEANUP.md) con Root, el instalador puede pedirte otra confirmación para borrar solo `cache`. La opción predeterminada es **No**. Comprueba el espacio libre en `/var/lib` antes de reintentar la instalación.

**No-root · Restauración de la fuente sin confirmar**

El televisor aún muestra la aplicación eliminada Clean Your TV como fuente. Con el mando, selecciona una entrada HDMI conectada o TV en directo y vuelve a intentar regresar a LG Home.

[Informar de un problema](../FEEDBACK.md) · [Recuperación — inglés](../RECOVERY.md) · [Actualizar o eliminar — inglés](../MAINTENANCE.md) · [Otros idiomas](../LANGUAGES.md)

### Eliminación sencilla

Si se interrumpe la instalación de Root Beta, conserva la conexión Root guardada y elige No-root por Root SSH para el mismo televisor. El instalador selecciona la recuperación al detectar la interrupción. Guarda tus preferencias antes de confirmar la eliminación. Si se solicita reiniciar, vuelve a elegir la misma conexión después. El instalador elimina automáticamente los archivos IPK verificados.

Elige **Desinstalar Clean Your TV** en Mantenimiento con la misma conexión guardada. Confirma una vez. Se eliminan las apps y archivos conocidos del proyecto que estén presentes y se omiten los ausentes, incluso después de una instalación parcial.

Si la instalación Root ofrece recuperar una eliminación anterior de No-root y el acceso SSH de Developer Mode ya no está disponible, elige **Desinstalar Clean Your TV** con la conexión Root guardada y confirma la eliminación completa. Una vez verificada, inicia la instalación Root por separado.

Cuando se indique, desconecta la alimentación del TV, vuelve a conectarla, espera a que vuelva la red. Espera o Quick Start no es un reinicio completo; CYTV no reinicia el TV automáticamente. Si la limpieza requiere acceso Root, usa tu conexión Root existente al mismo TV. Sin ese acceso, la limpieza queda incompleta. Si el TV está ocupado, espera y reintenta. Solo se muestra éxito tras verificar la limpieza final. Conserva las claves y los informes originales. Siguen vigentes los controles de emergencia y el consentimiento para compartir.

Si el instalador de escritorio espera al TV, elige **Continuar la desinstalación** cuando aparezca. Elige **Cancelar** para dejar de esperar o **Intentar de nuevo** para comprobar la conexión manualmente.

Si aparece **Volver a LG Home** en la pantalla de desinstalación, selecciónalo. Cuando el instalador verifique la restauración, elige **Continuar la desinstalación**. Si eliges **Volver a LG Home** directamente desde Mantenimiento, las aplicaciones se conservan.

Si en este paso el instalador No-root del ordenador ofrece repetir el emparejamiento, continúa y acepta la solicitud de CYTV en el televisor con el mando.

Si el instalador no puede verificar la desinstalación, la limpieza final, los controles del televisor o el resultado de la operación de paquetes, o indica que cambiaron rutas del proyecto, elige **Revisar opciones de recuperación** con la conexión original guardada. Confirma la continuación por separado si el instalador la ofrece. Si la recuperación de una instalación No-root ofrece **Ver estado del televisor**, elige esa opción y conserva los datos de recuperación.

Si el instalador no puede verificar el reinicio completo solicitado, guarda y adjunta el informe de diagnóstico. Conserva la conexión guardada y los datos de recuperación. No repitas los cortes de alimentación ni borres manualmente la operación pendiente.

Cuando el instalador de escritorio muestre **Se verificó la eliminación de Clean Your TV.**, elige **Cerrar** para terminar o **Configurar mi televisor** para iniciar una nueva instalación en el mismo televisor con la misma edición y conexión.

Si la configuración de Root se detiene después de la desinstalación, elige **Revisar opciones de recuperación** con la misma conexión guardada. Si se ofrece quitar ambas ediciones por completo, confirma solo si quieres empezar de cero. Espera a que se verifique la desinstalación.

**Reinstalar Root:** Elige **Configurar mi televisor → Root** con la conexión guardada y confirma **¿Reinstalar Root?**. El instalador restaura LG Home y elimina por completo Clean Your TV, incluidos sus actualizadores, Home Helper y las preferencias guardadas. Tras verificar la eliminación, instala y activa los paquetes y el entorno Root incluidos en ese instalador. Se conservan las demás apps del TV y el acceso root/SSH existente.

Si se pierde la conexión SSH durante la eliminación, deja abierto el instalador en el ordenador. Intentará volver a conectarse al mismo televisor y comprobar qué queda por eliminar. Una vez confirmada la eliminación completa, la reinstalación continuará automáticamente.

Si el instalador sigue sin poder confirmar la eliminación, detente. Conserva la conexión guardada y los datos de recuperación. Usa **Revisar opciones de recuperación** para consultar el siguiente paso antes de confirmar que quieres seguir eliminando archivos. En el mismo instalador, **Continuar la reinstalación de Root** puede reanudar la eliminación de inmediato. Cuando se verifique la eliminación, elige **Continuar la instalación de Root**. **Desinstalar Clean Your TV** por sí solo nunca inicia otra instalación. Al reinstalar, aparece preseleccionada tu opción actual para el botón Home.

Si el instalador te pide que restaures LG Home primero, elige **Mantenimiento → Volver a LG Home** con la misma conexión Root. Espera la confirmación y vuelve a iniciar la instalación.

Si el asistente pide un reinicio completo durante la limpieza, desconecta el televisor de la corriente, vuelve a enchufarlo y enciéndelo. Cuando arranque, elige **Ya reinicié el TV — comprobar y continuar**.

### Ajustar la configuración de LG y completar la recuperación de Root

En el instalador de escritorio, abre **Mantenimiento → Avanzado → Ajustar la configuración de LG (Debloat)** con la conexión guardada del televisor. Selecciona los ajustes que quieras cambiar, elige **Aplicar los ajustes seleccionados** y revisa los resultados. Si hay una operación pendiente, elige primero **Revisar opciones de recuperación** con su conexión original guardada.

- [Continuar la configuración de Root interrumpida en LG C3](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Usa el instalador de escritorio con el que iniciaste la configuración.
- [Actualización de Root interrumpida](../RECOVERY.md#interrupted-standalone-root-update)
- [Reversión interrumpida tras la recuperación desde el ordenador](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="python-opcional-para-root-en-v110"></a>
<a id="bloqueo-de-firmware-lg-en-120"></a>
<a id="novedades-de-130-recuperación-guiada-de-escritorio"></a>
<a id="novedades-de-130--12"></a>
<a id="candidato-sin-publicar-recuperación-de-sonido-hdmi-root"></a>
<a id="temas-154"></a>
<a id="categorías-de-ajustes-candidato-no-publicado"></a>
<a id="resolución-gráfica-automática-candidato"></a>
<a id="actualizaciones-y-eliminación"></a>
<a id="ayuda-y-más-instrucciones"></a>
<a id="temas"></a>
<a id="categorías-de-ajustes-154"></a>
<a id="resolución-gráfica-automática-160"></a>
<a id="espacio-de-almacenamiento"></a>

Referencias detalladas en inglés: [requisitos](../COMPATIBILITY.md) · [controles](../CONTROLS.md) · [temas](../THEMES.md) · [actualizaciones](../UPDATES.md).

<a id="candidato-unreleased-nodejs-antiguo-en-el-tv"></a>
<a id="nodejs-antiguo-en-el-tv-publicado-en-v1120"></a>
<a id="eliminación-sencilla-v1110"></a>

## Ajustes

Si no hay una preferencia guardada, el protector de pantalla está activado de forma predeterminada. Puedes desactivarlo en **Ajustes de Home → Protector de pantalla**.

En **Ajustes → Mosaicos y cuadrícula**, activa **Ordenar por frecuencia de uso**. El orden del dock se conserva. Mantén pulsado OK para mover u ocultar una tarjeta en el orden manual. Desactiva la opción para volver al orden manual. La opción también aparece al final de los ajustes del instalador cytv.

Usa ↑ ↓ para elegir una categoría y → u OK para entrar. ← vuelve a las categorías; Atrás vuelve primero a ellas y luego cierra los ajustes. Al volver a una sección se recupera el último control disponible. En Columnas, las flechas siguen la cuadrícula de tres columnas. En Idioma, el foco entra en el idioma seleccionado.

En **Temas**, pulsa la flecha derecha para ir a los temas instalados. Pulsa OK en una tarjeta para aplicar el tema. En **Añadir tema** puedes recibir un tema del ordenador o introducir su ID.

En **Galería de temas**, una flecha entre versiones indica que hay una actualización. Antes de eliminar una copia de Minimal, comprueba la versión y el origen. El **Original** es de @invrnt y el **Fork** es de @razdva122.

En **Ajustes → Botón Home → Formato de hora**, elige **Automático (región del TV)**, **12 horas** o **24 horas**.

**Ajustes → Informar de un error → Abrir formulario en GitHub**

Escanea el código QR para abrir el formulario en tu teléfono. Ambas opciones rellenan los datos disponibles del televisor, firmware, SDK de webOS, edición, Home, Helper, tema e idioma. Revísalos y describe el problema y los pasos para reproducirlo antes de enviar el informe.

En No-root, abre **Ajustes → Botón Home → Mantener HDMI o TV en directo al salir del modo de espera**.

Si el televisor sale del modo de espera mostrando una consola, la TV en directo u otra entrada, esa pantalla se mantiene abierta. El botón Home funciona como siempre. La opción está desactivada de forma predeterminada.

Si No-root no puede leer el estado de Home, elige Reintentar. Un control no disponible no significa que Home esté desactivado. En Fondos puedes subir una imagen desde el teléfono o CYTV; la calidad y el oscurecimiento aparecen cuando hay un fondo disponible. Eliminar un fondo personal requiere confirmación; Cancelar lo conserva.

## Tiempo

Abra Ajustes → Tiempo, debajo de Fondos. Active el tiempo y abra Ciudad para buscar y elegir la región y el país correctos, o seleccione Automático para obtener una ciudad aproximada según su conexión. Una VPN puede cambiar el resultado; si falta la ciudad o es incorrecta, use la búsqueda manual. La ciudad detectada o elegida aparece en ajustes. Elija °C / m/s o °F / mph y un formato disponible: breve, actual, detallado o cuatro días. La vista previa sigue el tema; Ejemplo indica datos de muestra. Liquid Glass solo admite el formato breve. Ribbon y Atmosphere no muestran el tiempo. Desactivarlo detiene las solicitudes y oculta ciudad, unidades y formato; la selección de fuente sigue disponible. Durante un fallo pueden mantenerse datos recientes temporalmente; después se ocultan hasta poder actualizarlos.

Elija la fuente del pronóstico: Auto, MET Norway u Open-Meteo. Auto empieza con MET Norway, prueba Open-Meteo una vez si falla y después reutiliza la última fuente que funcionó y su caché. La selección manual nunca cambia de fuente automáticamente. Los ajustes nuevos usan Auto; los guardados sin fuente conservan Open-Meteo. Se muestra la fuente real. La disponibilidad depende de la red. La aplicación consulta MET como máximo una vez cada tres horas; la caché caduca a las seis horas. Los campos ausentes se ocultan: MET no ofrece sensación térmica ni probabilidad de precipitación. Los rangos diarios resumen puntos del pronóstico, no extremos medidos.

Las coordenadas se envían a api.met.no o api.open-meteo.com y las búsquedas de ciudades a geocoding-api.open-meteo.com. La ubicación automática opcional transmite la IP pública a get.geojs.io. Las conexiones usan HTTPS; no hace falta una clave API. La ubicación, fuente y caché se guardan en el televisor. Fuentes de datos incluye condiciones y créditos, como el Instituto Meteorológico Noruego (MET Norway, CC BY 4.0).

El botón Fuentes de datos del encabezado Tiempo abre la información de servicios y licencias.

## Fondo desde el iPhone

Abre Ajustes → Fondos → Subir un fondo personal → Subir desde el teléfono y escanea el código. Elige JPG, PNG o HEIC/HEIF, recorta, acepta el límite de calidad y envía. Selecciona Aplicar en el TV. Safari usa HEIC nativo; Chrome, Firefox y otros navegadores modernos usan el decodificador local incluido cuando hace falta. La conversión ocurre en el teléfono, sin servicio externo. Cancelar o elegir otro archivo detiene la conversión. Entrada: 32 MiB y 50 millones de píxeles; salida: hasta 1080p y 2 MiB. Si falla, prueba otra foto o JPG/PNG. Es para la página del teléfono, no la app Mac.

## Configura tu Clean Your TV

Antes de elegir un tema, usa **Debloat** para seleccionar los ajustes de publicidad, recomendaciones, privacidad y notificaciones de LG que quieras cambiar. Revisa cada resultado. Si el instalador no puede leer el valor original, no podrá guardarlo para restaurarlo automáticamente. Elige **Omitir Debloat** para conservar los ajustes actuales.

Si el televisor rechaza un cambio, consulta la [guía de privacidad para tu modelo con el mando (en inglés)](../PRIVACY.md).

Ambas ediciones pueden desactivar las transmisiones promocionales de LG si el televisor ofrece el ajuste.

En Privacidad puedes desactivar por separado el envío a LG de registros de depuración y de fallos. Si no se puede leer su valor original, se omite ese ajuste. En No-root, el firmware puede rechazar el cambio. Algunos televisores vuelven a activar el envío de registros de depuración al arrancar. Comprueba el ajuste después de reiniciar.

Para deshacer un solo cambio, abre Debloat en Mantenimiento con la misma conexión guardada del televisor. Elige el ajuste, revisa el valor original y confirma. En televisores compatibles, puedes desactivar el inicio automático de LG Channels en Todos los ajustes → General → Canales → Inicio automático de LG Channels.

En la edición Root, abre Mantenimiento → Debloat → Bloqueo de dominios de publicidad y rastreo. Actívalo para bloquear ciertos dominios en este televisor. Desactívalo para recuperar el archivo hosts original. Algunas aplicaciones pueden seguir mostrando anuncios. Revisa el ajuste después de actualizar Root.

Durante la desinstalación, puedes restaurar los ajustes originales de Debloat guardados. Si omites la restauración, la desinstalación continúa sin cambiar esos ajustes.

Después de instalar correctamente, elige Classic, Liquid Glass o Ribbon y activa o desactiva el tiempo. Ribbon no admite el tiempo; Liquid Glass usa el formato compacto. La ciudad se estima por tu conexión y puedes cambiarla en Home.

No-root con Developer Mode ofrece renovación automática; sigue revisando el temporizador oficial. En las nuevas instalaciones de No-root mediante un acceso SSH root existente, la pestaña Developer Mode está oculta. Root permite bloquear actualizaciones de firmware LG mediante Homebrew Channel, incluidas las de seguridad; requiere un reinicio real desde Homebrew Channel. Las actualizaciones de CYTV son independientes.

Conservar ajustes actuales omite la personalización. El interruptor muestra el estado actual de la función del modo. Los ajustes que no cambies se conservan. Reinstalar Root sigue eliminando las preferencias CYTV como se describe arriba. Comprueba la apariencia en el TV y las opciones sin confirmar en Home antes de reintentar.

## Actualizaciones en un televisor con root

Si Root solo muestra **Actualizaciones de software → Recuperación**, abre esa opción para consultar el estado y las opciones de recuperación. En este caso no puedes actualizar desde el televisor.

Si está configurado System Updater con actualización propia, usa **Actualizaciones de software → Abrir el centro de actualizaciones → Actualizar todo** para Root o No-root en un televisor con root. Mantén el televisor encendido hasta terminar. Para reparar solo el actualizador, abre Home y elige **Actualizaciones de software → Abrir el centro de actualizaciones → Recuperación → Reinstalar System Updater**; Home y tus ajustes se conservan. No-root sin acceso root sigue usando la instalación desde el ordenador. Para actualizar No-root con Ribbon, usa esta actualización completa o el instalador del ordenador. Un Home Updater independiente antiguo puede indicar que la actualización firmada no está disponible.

- Si el instalador mostraba **Root (experimental)**, omite las actualizaciones desde el televisor y la configuración de System Updater. Para cambiar de versión hay que reinstalar desde el ordenador. Confirma **¿Reinstalar Root?** solo si aceptas perder los ajustes de CYTV.
- En una instalación estándar de Root, usa **Actualizar todo** solo si el botón está activo y la lista incluye **Entorno de control de Home**.
- El antiguo **Actualizador Root** independiente solo actualiza Home. Para actualizar toda la instalación estándar de Root, [configura primero System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer) y después elige **Actualizar Root desde este equipo**.
- Usa la conexión Root guardada en el instalador actual. Para conservar los ajustes, elige actualizar en vez de reinstalar. Cancela la solicitud de desinstalación pendiente solo si quieres conservar Home.

Si no sabes qué instalación tienes, no hay una actualización disponible o hay una recuperación pendiente, detente. En el ordenador, elige **Mantenimiento → Ver estado del televisor** y usa la conexión guardada.
