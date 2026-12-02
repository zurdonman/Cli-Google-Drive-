package com.example.audiocutter

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.util.Log
import android.view.View
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import java.io.*

class MainActivity : AppCompatActivity() {

    private lateinit var btnSelectAudio: Button
    private lateinit var btnSelectFolder: Button
    private lateinit var btnSelectLogFolder: Button
    private lateinit var btnCut: Button
    private lateinit var btnSaveLog: Button
    private lateinit var tvAudioPath: TextView
    private lateinit var tvFolderPath: TextView
    private lateinit var tvLogPath: TextView
    private lateinit var tvCrashLog: TextView
    
    private lateinit var radioGroupMode: RadioGroup
    private lateinit var etProportional: EditText
    private lateinit var etMemory: EditText
    private lateinit var etStartTime: EditText
    private lateinit var etEndTime: EditText

    private var audioUri: Uri? = null
    private var folderUri: Uri? = null
    private var logFolderUri: Uri? = null
    private var audioSize: Long = 0L
    
    private val logLines = mutableListOf<String>()

    private val REQUEST_CODE_AUDIO = 101
    private val REQUEST_CODE_FOLDER = 102
    private val REQUEST_CODE_LOG_FOLDER = 103
    private val REQUEST_PERMISSION = 104

    override fun onCreate(savedInstanceState: Bundle?) {
        // Captura crashes globales y los guarda en archivo para depuración
        val defaultHandler = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            try {
                val crashMsg = "CRASH en hilo ${thread.name}: ${throwable.message}\n${Log.getStackTraceString(throwable)}"
                Log.e("AudioCutter", crashMsg)
                addLog(crashMsg)
                // Guardar en archivo local siempre accesible
                try {
                    val f = File(getExternalFilesDir(null), "crash_${System.currentTimeMillis()}.txt")
                    FileWriter(f).use { it.write(crashMsg + "\n\nLOGS:\n" + logLines.joinToString("\n")) }
                } catch (_: Exception) {}
            } catch (_: Exception) {}
            // Llamar al handler original para que muestre dialog sistema
            defaultHandler?.uncaughtException(thread, throwable)
        }

        try {
            super.onCreate(savedInstanceState)
            setContentView(R.layout.activity_main)

            btnSelectAudio = findViewById(R.id.btnSelectAudio)
            btnSelectFolder = findViewById(R.id.btnSelectFolder)
            btnSelectLogFolder = findViewById(R.id.btnSelectLogFolder)
            btnCut = findViewById(R.id.btnCut)
            btnSaveLog = findViewById(R.id.btnSaveLog)
            tvAudioPath = findViewById(R.id.tvAudioPath)
            tvFolderPath = findViewById(R.id.tvFolderPath)
            tvLogPath = findViewById(R.id.tvLogPath)
            tvCrashLog = findViewById(R.id.tvCrashLog)
            
            radioGroupMode = findViewById(R.id.radioGroupMode)
            etProportional = findViewById(R.id.etProportional)
            etMemory = findViewById(R.id.etMemory)
            etStartTime = findViewById(R.id.etStartTime)
            etEndTime = findViewById(R.id.etEndTime)

            // Permisos opcionales - SAF no los necesita, pero pedimos solo si existen
            try {
                val permissions = arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE)
                if (permissions.any { ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }) {
                    ActivityCompat.requestPermissions(this, permissions, REQUEST_PERMISSION)
                }
            } catch (e: Exception) { addLog("Permisos ignorados: ${e.message}") }

            btnSelectAudio.setOnClickListener {
                try {
                    val intent = Intent(Intent.ACTION_GET_CONTENT).apply { type = "audio/*"; addCategory(Intent.CATEGORY_OPENABLE) }
                    startActivityForResult(Intent.createChooser(intent, "Selecciona audio"), REQUEST_CODE_AUDIO)
                } catch (e: Exception) { Toast.makeText(this, "Error abrir selector: ${e.message}", Toast.LENGTH_LONG).show(); addLog("Error selector audio: $e") }
            }

            btnSelectFolder.setOnClickListener {
                try {
                    val intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
                    startActivityForResult(intent, REQUEST_CODE_FOLDER)
                } catch (e: Exception) { Toast.makeText(this, "Error carpetas: ${e.message}", Toast.LENGTH_LONG).show() }
            }

            btnSelectLogFolder.setOnClickListener {
                try {
                    val intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
                    startActivityForResult(intent, REQUEST_CODE_LOG_FOLDER)
                } catch (e: Exception) { Toast.makeText(this, "Error carpetas log: ${e.message}", Toast.LENGTH_LONG).show() }
            }

            btnCut.setOnClickListener { cutAudio() }
            btnSaveLog.setOnClickListener { saveLogToFolder() }
            
            radioGroupMode.setOnCheckedChangeListener { _, checkedId ->
                etProportional.visibility = View.GONE
                etMemory.visibility = View.GONE
                etStartTime.visibility = View.GONE
                etEndTime.visibility = View.GONE
                when (checkedId) {
                    R.id.rbProportional -> etProportional.visibility = View.VISIBLE
                    R.id.rbMemory -> etMemory.visibility = View.VISIBLE
                    R.id.rbSeconds -> {
                        etStartTime.visibility = View.VISIBLE
                        etEndTime.visibility = View.VISIBLE
                    }
                }
            }
            radioGroupMode.check(R.id.rbProportional)
            addLog("App iniciada OK - onCreate completado sin crash. Android ${android.os.Build.VERSION.SDK_INT}")
        } catch (e: Throwable) {
            // Si falla el inflado de layout/theme, mostramos error en vez de cerrar sin mensaje
            Log.e("AudioCutter", "FATAL onCreate", e)
            try {
                // Intentar mostrar layout mínimo de error
                val tv = TextView(this)
                tv.text = "Error al iniciar Audio Cutter:\n${e.message}\n\n${Log.getStackTraceString(e).take(2000)}\n\nReinstala la v1.2 y envía captura."
                tv.setPadding(32,32,32,32)
                setContentView(tv)
                Toast.makeText(this, "Crash onCreate: ${e.message}", Toast.LENGTH_LONG).show()
            } catch (_: Throwable) {}
            // Guardar crash a archivo
            try {
                val f = File(getExternalFilesDir(null), "crash_onCreate_${System.currentTimeMillis()}.txt")
                FileWriter(f).use { it.write(Log.getStackTraceString(e)) }
            } catch (_: Exception) {}
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode == RESULT_OK) {
            when (requestCode) {
                REQUEST_CODE_AUDIO -> {
                    audioUri = data?.data
                    try {
                        audioSize = audioUri?.let { contentResolver.openAssetFileDescriptor(it, "r")?.length ?: 0 } ?: 0L
                    } catch (e: Exception) { audioSize = 0L; addLog("size error $e") }
                    tvAudioPath.text = "Audio: ${audioUri.toString().take(80)} (${audioSize / 1024 / 1024} MB)"
                    addLog("Audio seleccionado: $audioUri size=$audioSize")
                }
                REQUEST_CODE_FOLDER -> {
                    folderUri = data?.data
                    try {
                        contentResolver.takePersistableUriPermission(folderUri!!, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
                    } catch (e: Exception) { addLog("No se pudo persistir permiso carpeta: ${e.message}") }
                    tvFolderPath.text = "Carpeta destino: ${folderUri.toString().take(80)}"
                    addLog("Carpeta destino seleccionada: $folderUri")
                }
                REQUEST_CODE_LOG_FOLDER -> {
                    logFolderUri = data?.data
                    try {
                        contentResolver.takePersistableUriPermission(logFolderUri!!, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
                    } catch (e: Exception) { addLog("No se pudo persistir permiso log: ${e.message}") }
                    tvLogPath.text = "Carpeta Log: ${logFolderUri.toString().take(80)}"
                    addLog("Carpeta log seleccionada: $logFolderUri")
                }
            }
        }
    }

    private fun cutAudio() {
        if (audioUri == null) {
            Toast.makeText(this, "Selecciona un audio primero (botón 1)", Toast.LENGTH_SHORT).show()
            addLog("Error: Falta audio")
            return
        }
        if (folderUri == null) {
            Toast.makeText(this, "Selecciona carpeta de destino (botón 2)", Toast.LENGTH_SHORT).show()
            addLog("Error: Falta carpeta destino")
            return
        }

        val mode = radioGroupMode.checkedRadioButtonId
        
        Thread {
            try {
                val totalSize = audioUri?.let { contentResolver.openAssetFileDescriptor(it, "r")?.length ?: 0 } ?: 0L
                addLog("Inicio corte: totalSize=$totalSize bytes mode=$mode")
                if (totalSize <= 0) throw IOException("No se pudo leer tamaño del audio (0 bytes)")
                
                when (mode) {
                    R.id.rbProportional -> {
                        val partsStr = etProportional.text.toString().trim()
                        var parts = partsStr.toIntOrNull() ?: 2
                        if (parts < 1) parts = 1
                        if (parts > 50) parts = 50
                        val partSize = if (parts > 0) totalSize / parts else totalSize
                        addLog("Modo proporcional: $parts trozos, partSize=$partSize")
                        for (i in 0 until parts) {
                            val start = i * partSize
                            val end = if (i == parts - 1) totalSize else (i + 1) * partSize
                            saveChunkByUri(start, end, "parte_${i + 1}_de_${parts}.mp3")
                            addLog("Cortado trozo ${i + 1}/$parts : $start a $end")
                        }
                    }
                    R.id.rbMemory -> {
                        val mbStr = etMemory.text.toString().trim()
                        var mb = mbStr.toIntOrNull() ?: 5
                        if (mb < 1) mb = 1
                        val chunkSize = mb * 1024L * 1024L
                        addLog("Modo memoria: ${mb}MB por trozo = $chunkSize bytes")
                        var offset = 0L
                        var part = 1
                        while (offset < totalSize) {
                            val end = minOf(offset + chunkSize, totalSize)
                            saveChunkByUri(offset, end, "parte_${part}_${mb}MB.mp3")
                            addLog("Cortado memoria parte $part: $offset a $end")
                            offset = end
                            part++
                        }
                    }
                    R.id.rbSeconds -> {
                        saveChunkByUri(0, totalSize, "corte_completo.mp3")
                        addLog("Modo segundos - copiado completo (placeholder, se implementará con MediaExtractor)")
                    }
                }
                runOnUiThread {
                    Toast.makeText(this, "¡Corte completado! Revisa la carpeta destino.", Toast.LENGTH_LONG).show()
                }
                addLog("Corte completado correctamente")
            } catch (e: Exception) {
                Log.e("AudioCutter", "Error corte", e)
                addLog("ERROR corte: ${e.message} - ${Log.getStackTraceString(e).take(600)}")
                runOnUiThread {
                    Toast.makeText(this, "Error: ${e.message} - Guarda el log (botón 5)", Toast.LENGTH_LONG).show()
                }
            }
        }.start()
    }

    private fun saveChunkByUri(start: Long, end: Long, fileName: String) {
        val inputStream = contentResolver.openInputStream(audioUri!!) ?: throw IOException("No se pudo abrir audio")
        // Skipping manual con bucle porque skip() no garantiza todo
        var toSkip = start
        while (toSkip > 0) {
            val skipped = inputStream.skip(toSkip)
            if (skipped <= 0) break
            toSkip -= skipped
        }
        val docUri = folderUri!!
        val newFileUri = androidx.documentfile.provider.DocumentFile.fromTreeUri(this, docUri)?.createFile("audio/mpeg", fileName)?.uri
                ?: throw IOException("No se pudo crear archivo en carpeta destino. Verifica permisos de escritura.")
        val outputStream = contentResolver.openOutputStream(newFileUri) ?: throw IOException("No se pudo abrir salida")
        val buffer = ByteArray(8192)
        var bytesRead: Int
        var current = start
        while (current < end) {
            val toRead = minOf(buffer.size.toLong(), end - current).toInt()
            bytesRead = inputStream.read(buffer, 0, toRead)
            if (bytesRead == -1) break
            outputStream.write(buffer, 0, bytesRead)
            current += bytesRead
        }
        inputStream.close()
        outputStream.close()
        addLog("Guardado: $fileName en $docUri")
    }

    private fun saveLogToFolder() {
        if (logFolderUri == null) {
            Toast.makeText(this, "Selecciona primero la carpeta para el log (botón 3)", Toast.LENGTH_SHORT).show()
            // Guardar de emergencia en carpeta privada para que puedas encontrarlo
            try {
                val f = File(getExternalFilesDir(null), "audiocutter_log_${System.currentTimeMillis()}.txt")
                FileWriter(f).use { w -> logLines.forEach { w.write(it + "\n") } }
                Toast.makeText(this, "Log emergencia guardado en: ${f.absolutePath}", Toast.LENGTH_LONG).show()
                tvCrashLog.visibility = View.VISIBLE
                tvCrashLog.text = "Log emergencia: ${f.absolutePath}"
            } catch (e: Exception) { Toast.makeText(this, "Error log: ${e.message}", Toast.LENGTH_LONG).show() }
            return
        }
        Thread {
            try {
                val docFile = androidx.documentfile.provider.DocumentFile.fromTreeUri(this, logFolderUri!!)
                val logName = "audiocutter_log_${System.currentTimeMillis()}.txt"
                val newLogUri = docFile?.createFile("text/plain", logName)?.uri
                    ?: throw IOException("No se pudo crear archivo de log")
                contentResolver.openOutputStream(newLogUri)?.use { os ->
                    OutputStreamWriter(os).use { w ->
                        logLines.forEach { w.write(it + "\n") }
                    }
                }
                try {
                    val localFile = File(getExternalFilesDir(null), logName)
                    FileWriter(localFile).use { w -> logLines.forEach { w.write(it + "\n") } }
                } catch (_: Exception) {}
                runOnUiThread {
                    Toast.makeText(this, "Log guardado: $logName", Toast.LENGTH_LONG).show()
                }
                addLog("Log guardado en: $newLogUri")
            } catch (e: Exception) {
                Log.e("AudioCutter", "Error guardar log", e)
                runOnUiThread {
                    Toast.makeText(this, "Error log: ${e.message}", Toast.LENGTH_LONG).show()
                }
            }
        }.start()
    }

    private fun addLog(msg: String) {
        val ts = java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.getDefault()).format(java.util.Date())
        logLines.add("[$ts] $msg")
        Log.d("AudioCutter", msg)
    }
}
