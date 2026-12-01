# Aplicación: Audio Cutter Release (Nombre: AudioCutter_Release_v1.0.apk)

## Propósito
Aplicación **Plug & Play** para cortar audios en trozos, generada dentro del repositorio `Cli-Google-Drive-`.
El nombre de la aplicación en el release es **AudioCutter_Release_v1.0.apk** para distinguirla de otras aplicaciones.

## Modos de corte (Plug & Play)
1. **Trozos proporcionales**: Elige cuántos trozos quieres (ej. 2, 3, 4...) y la app los divide equitativamente.
2. **Trozos por memoria**: Elige el tamaño de cada trozo (ej. 5 MB, 10 MB...) y la app los corta según el tamaño.
3. **Segundos (Inicio - Fin)**: Elige el inicio y fin en segundos (opcional).

## Botón de Log
- **Botón "Guardar Log en Carpeta"**: Permite seleccionar una carpeta específica para guardar el archivo de log (`audiocutter_log_TIMESTAMP.txt`) con los detalles del corte y errores.

## Permisos
- **Lectura/Escritura**: Permisos de almacenamiento (READ/WRITE/MANAGE_EXTERNAL_STORAGE) para asegurar que la app pueda leer el audio, escribir los trozos y guardar el log en cualquier carpeta.

## Estructura de la carpeta
- `audio-cutter-app/`
  - `app/` (código fuente)
  - `build.gradle`
  - `settings.gradle`
  - `README.md`
  - `release/` (aquí iría la APK generada por GitHub Actions)

## Código fuente (resumen)
- **MainActivity.kt**: Lógica de corte (proporcional, memoria, segundos) + Log.
- **AndroidManifest.xml**: Permisos para leer/escribir archivos y gestionar carpetas.
- **activity_main.xml**: Interfaz de usuario sencilla (Plug & Play) + Botón Log.

## GitHub Actions (Compilación automática)
- Archivo: `.github/workflows/audio-cutter-release.yml`
- Se compila en `ubuntu-latest` con JDK 17 y Android SDK 34.
- La APK se sube como artefacto con el nombre `AudioCutter_Release_v1.0.apk`.

## Instrucciones para el usuario
1. Instala la APK `AudioCutter_Release_v1.0.apk` en tu móvil Android.
2. Abre la aplicación.
3. **Paso 1**: Selecciona el audio (puedes enviar trozos pequeños si el audio entero es muy grande).
4. **Paso 2**: Selecciona la carpeta de destino.
5. **Paso 3**: Selecciona la carpeta para el Log (opcional, pero recomendado para depuración).
6. **Paso 4**: Elige el modo de corte:
   - **Proporcional**: Introduce el número de trozos (ej. 3).
   - **Memoria**: Introduce el tamaño por trozo (ej. 5 MB).
   - **Segundos**: Introduce inicio y fin (opcional).
7. **Paso 5**: Pulsa "Cortar y Guardar (Plug & Play)".
8. **Paso 6**: Pulsa "Guardar Log en Carpeta" para guardar el registro de errores/éxitos.

## Licencia
MIT (como el resto del repo).

## Contacto
Si tienes problemas, envía el log y los trozos de audio (no el entero) y te ayudaré a depurar.
