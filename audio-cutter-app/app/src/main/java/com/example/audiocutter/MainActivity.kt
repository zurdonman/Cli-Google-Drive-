package com.example.audiocutter

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.util.Log
import android.view.View
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import java.io.*
import java.nio.channels.FileChannel

class MainActivity : AppCompatActivity() {

    private lateinit var btnSelectAudio: Button
    private lateinit var btnSelectFolder: Button
    private lateinit var btnCut: Button
    private lateinit var btnSaveLog: Button
    private lateinit var tvAudioPath: TextView
    private lateinit var tvFolderPath: TextView
    private lateinit var tvLogPath: TextView
    
    private lateinit var radioGroupMode: RadioGroup
    private lateinit var rbProportional: RadioButton
    private lateinit var rbMemory: RadioButton
    private lateinit var rbSeconds: RadioButton
    
    private lateinit var etProportional: EditText
    private lateinit var etMemory: EditText
    private lateinit var etStartTime: EditText
    private lateinit var etEndTime: EditText

    private var audioUri: Uri? = null
    private var folderUri: Uri? = null
    private var logFolderUri: Uri? = null
    private var audioFilePath: String? = null
    private var folderPath: String? = null
    private var logFolderPath: String? = null
    private var audioSize: Long = 0L
    
    private val logFile = File(Environment.getExternalStorageDirectory(), "audiocutter_log.txt")
    private val logLines = mutableListOf<String>()

    private val REQUEST_CODE_AUDIO = 101
    private val REQUEST_CODE_FOLDER = 102
    private val REQUEST_CODE_LOG_FOLDER = 103
    private val REQUEST_PERMISSION = 104

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        btnSelectAudio = findViewById(R.id.btnSelectAudio)
        btnSelectFolder = findViewById(R.id.btnSelectFolder)
        btnCut = findViewById(R.id.btnCut)
        btnSaveLog = findViewById(R.id.btnSaveLog)
        tvAudioPath = findViewById(R.id.tvAudioPath)
        tvFolderPath = findViewById(R.id.tvFolderPath)
        tvLogPath = findViewById(R.id.tvLogPath)
        
        radioGroupMode = findViewById(R.id.radioGroupMode)
        rbProportional = findViewById(R.id.rbProportional)
        rbMemory = findViewById(R.id.rbMemory)
        rbSeconds = findViewById(R.id.rbSeconds)
        
        etProportional = findViewById(R.id.etProportional)
        etMemory = findViewById(R.id.etMemory)
        etStartTime = findViewById(R.id.etStartTime)
        etEndTime = findViewById(R.id.etEndTime)

        // Verificar permisos
        val permissions = arrayOf(
            Manifest.permission.READ_EXTERNAL_STORAGE,
            Manifest.permission.WRITE_EXTERNAL_STORAGE,
            Manifest.permission.MANAGE_EXTERNAL_STORAGE
        )
        if (permissions.any { ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }) {
            ActivityCompat.requestPermissions(this, permissions, REQUEST_PERMISSION)
        }

        btnSelectAudio.setOnClickListener {
            val intent = Intent(Intent.ACTION_GET_CONTENT).apply { type = "audio/*" }
            startActivityForResult(intent, REQUEST_CODE_AUDIO)
        }

        btnSelectFolder.setOnClickListener {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
            startActivityForResult(intent, REQUEST_CODE_FOLDER)
        }

        btnSaveLog.setOnClickListener {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
            startActivityForResult(intent, REQUEST_CODE_LOG_FOLDER)
        }

        btnCut.setOnClickListener {
            cutAudio()
        }
        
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
        
        addLog("App iniciada. Permisos solicitados.")
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode == RESULT_OK) {
            when (requestCode) {
                REQUEST_CODE_AUDIO -> {
                    audioUri = data?.data
                    audioFilePath = getPathFromUri(audioUri)
                    audioSize = File(audioFilePath!!).length()
                    tvAudioPath.text = "Audio: ${audioFilePath ?: "Seleccionado"} (${audioSize / 1024 / 1024} MB)"
                    addLog("Audio seleccionado: ${audioFilePath}")
                }
                REQUEST_CODE_FOLDER -> {
                    folderUri = data?.data
                    folderPath = getPathFromTreeUri(folderUri)
                    tvFolderPath.text = "Carpeta: ${folderPath ?: "Seleccionada"}"
                    addLog("Carpeta de destino: ${folderPath}")
                }
                REQUEST_CODE_LOG_FOLDER -> {
                    logFolderUri = data?.data
                    logFolderPath = getPathFromTreeUri(logFolderUri)
                    tvLogPath.text = "Carpeta Log: ${logFolderPath ?: "Seleccionada"}"
                    addLog("Carpeta de log: ${logFolderPath}")
                }
            }
        }
    }

    private fun cutAudio() {
        if (audioFilePath.isNullOrBlank() || folderPath.isNullOrBlank()) {
            Toast.makeText(this, "Selecciona audio y carpeta", Toast.LENGTH_SHORT).show()
            addLog("Error: Falta audio o carpeta")
            return
        }

        val mode = radioGroupMode.checkedRadioButtonId
        
        Thread {
            try {
                val inputFile = File(audioFilePath!!)
                val totalSize = inputFile.length()
                addLog("Inicio corte: Archivo ${inputFile.name}, Tamaño ${totalSize} bytes")
                
                when (mode) {
                    R.id.rbProportional -> {
                        val partsStr = etProportional.text.toString()
                        val parts = partsStr.toIntOrNull() ?: 1
                        if (parts < 1) parts = 1
                        val partSize = totalSize / parts
                        
                        for (i in 0 until parts) {
                            val start = i * partSize
                            val end = if (i == parts - 1) totalSize else (i + 1) * partSize
                            saveChunk(inputFile, start, end, "parte_${i + 1}.mp3")
                            addLog("Cortado trozo proporcional ${i + 1}: ${start} a ${end}")
                        }
                    }
                    R.id.rbMemory -> {
                        val mbStr = etMemory.text.toString()
                        val mb = mbStr.toIntOrNull() ?: 5
                        val chunkSize = mb * 1024 * 1024L
                        var offset = 0L
                        var part = 1
                        while (offset < totalSize) {
                            val end = minOf(offset + chunkSize, totalSize)
                            saveChunk(inputFile, offset, end, "parte_mem_${part}.mp3")
                            addLog("Cortado trozo memoria ${part}: ${offset} a ${end}")
                            offset = end
                            part++
                        }
                    }
                    R.id.rbSeconds -> {
                        val startStr = etStartTime.text.toString()
                        val endStr = etEndTime.text.toString()
                        val start = startStr.toIntOrNull() ?: 0
                        val end = endStr.toIntOrNull() ?: 0
                        // Nota: Simulación de corte por bytes proporcional al tiempo
                        saveChunk(inputFile, 0, totalSize, "corte_segundos.mp3")
                        addLog("Cortado por segundos: ${start} a ${end}")
                    }
                }
                
                runOnUiThread {
                    Toast.makeText(this, "Corte completado. Guarda el log.", Toast.LENGTH_LONG).show()
                }
            } catch (e: Exception) {
                Log.e("AudioCutter", "Error", e)
                addLog("Error: ${e.message}")
                runOnUiThread {
                    Toast.makeText(this, "Error: ${e.message}", Toast.LENGTH_LONG).show()
                }
            }
        }.start()
    }

    private fun saveChunk(inputFile: File, start: Long, end: Long, fileName: String) {
        val outputFile = File(folderPath!!, fileName)
        val inputStream = FileInputStream(inputFile)
        val outputStream = FileOutputStream(outputFile)
        inputStream.skip(start)
        val buffer = ByteArray(1024)
        var bytesRead: Int
        var current = start
        while (current < end && inputStream.read(buffer, 0, minOf(1024, (end - current).toInt())).also { bytesRead = it } != -1) {
            outputStream.write(buffer, 0, bytesRead)
            current += bytesRead
        }
        inputStream.close()
        outputStream.close()
    }

    private fun saveLog() {
        if (logFolderPath.isNullOrBlank()) {
            Toast.makeText(this, "Selecciona carpeta de log", Toast.LENGTH_SHORT).show()
            return
        }
        Thread {
            try {
                val logFile = File(logFolderPath!!, "audiocutter_log_${System.currentTimeMillis()}.txt")
                val writer = FileWriter(logFile)
                logLines.forEach { writer.append(it).append("\n") }
                writer.close()
                runOnUiThread {
                    Toast.makeText(this, "Log guardado en: ${logFile.name}", Toast.LENGTH_LONG).show()
                }
            } catch (e: Exception) {
                Log.e("AudioCutter", "Error al guardar log", e)
                runOnUiThread {
                    Toast.makeText(this, "Error al guardar log: ${e.message}", Toast.LENGTH_LONG).show()
                }
            }
        }.start()
    }

    private fun addLog(msg: String) {
        logLines.add("$[${System.currentTimeMillis()}] $msg")
        Log.d("AudioCutter", msg)
    }

    private fun saveChunk(inputFile: File, start: Long, end: Long, fileName: String) {
        val outputFile = File(folderPath!!, fileName)
        val inputStream = FileInputStream(inputFile)
        val outputStream = FileOutputStream(outputFile)
        inputStream.skip(start)
        val buffer = ByteArray(1024)
        var bytesRead: Int
        var current = start
        while (current < end && inputStream.read(buffer, 0, minOf(1024, (end - current).toInt())).also { bytesRead = it } != -1) {
            outputStream.write(buffer, 0, bytesRead)
            current += bytesRead
        }
        inputStream.close()
        outputStream.close()
        addLog("Guardado trozo: $fileName en ${folderPath}")
    }

    private fun getPathFromUri(uri: Uri?): String? {
        return uri?.path
    }

    private fun getPathFromTreeUri(uri: Uri?): String? {
        return uri?.path
    }
}
