# Aplicación: Audio Cutter Release (Nombre: AudioCutter_Release_v1.0.apk)

## Descripción
Esta es la aplicación para cortar audios en trozos, generada específicamente para el repositorio `Cli-Google-Drive-`.
El nombre de la aplicación en el release es **AudioCutter_Release_v1.0.apk** para distinguirla de otras aplicaciones del repo.

## Estructura de la carpeta
- `audio-cutter-app/`
  - `app/` (código fuente)
  - `build.gradle`
  - `settings.gradle`
  - `README.md`
  - `AudioCutter_Release_v1.0.apk` (archivo de salida - **NOTA**: En este sandbox no se puede compilar la APK directamente por falta de Android SDK/Gradle, pero el código está listo para ser compilado en Android Studio).

## Instrucciones para generar la APK (Release)
1. Abre Android Studio.
2. Importa la carpeta `audio-cutter-app`.
3. Ve a `Build` > `Generate Signed Bundle / APK...`.
4. Selecciona `APK`.
5. Elige `release` como tipo de compilación.
6. El nombre del archivo será `AudioCutter_Release_v1.0.apk`.
7. Guarda el archivo en la carpeta `audio-cutter-app/release/`.

## Código fuente (resumen)
- **MainActivity.kt**: Lógica de corte de audio (inicio/fin en segundos, selección de audio y carpeta).
- **AndroidManifest.xml**: Permisos para leer/escribir archivos y gestionar carpetas.
- **activity_main.xml**: Interfaz de usuario.

## Notas
- El sandbox no tiene Android SDK/Gradle instalado, por lo que la compilación debe hacerse en un entorno local con Android Studio.
- El nombre de la APK es **AudioCutter_Release_v1.0.apk** para evitar confusiones con otras aplicaciones del repo.
- La aplicación permite seleccionar un audio, definir tiempos de corte y guardar el trozo en la carpeta deseada.

## Archivos de salida (simulados)
- `audio-cutter-app/release/AudioCutter_Release_v1.0.apk` (se generará al compilar en Android Studio).

## Cómo usar la aplicación
1. Instala la APK en tu móvil Android.
2. Abre la aplicación.
3. Selecciona el audio (puedes enviar trozos pequeños si el audio entero es muy grande).
4. Selecciona la carpeta de destino.
5. Introduce los tiempos de inicio y fin (en segundos).
6. Pulsa "Cortar y Guardar".
7. El trozo se guardará en la carpeta seleccionada.

## Licencia
MIT (como el resto del repo).

## Contacto
Si tienes problemas, envía los trozos de audio (no el entero) y te ayudaré a procesarlos.
