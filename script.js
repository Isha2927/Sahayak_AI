// =====================================
// Send Text Message
// =====================================

async function sendMessage() {

    const input = document.getElementById("user-input");
    const message = input.value.trim();

    if (!message) return;

    addMessage("user", message);

    input.value = "";

    const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message })
    });

    const data = await response.json();

    addMessage("bot", data.reply);

    // 🔊 Play AI voice (gTTS from backend)
    playAudio(data.audio);
}


// =====================================
// ENTER key support
// =====================================

document.getElementById("user-input")
.addEventListener("keypress", function(e) {
    if (e.key === "Enter") {
        sendMessage();
    }
});


// =====================================
// Add message to chat
// =====================================

function addMessage(sender, text) {

    const chatBox = document.getElementById("chat-box");

    const msgDiv = document.createElement("div");
    msgDiv.className = `message ${sender}`;

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.innerText = text;

    msgDiv.appendChild(bubble);
    chatBox.appendChild(msgDiv);

    chatBox.scrollTop = chatBox.scrollHeight;
}


// =====================================
// 🔊 Play Audio (NEW FIXED)
// =====================================

let currentAudio = null;

function playAudio(audioPath) {

    // Stop previous audio
    if (currentAudio) {
        currentAudio.pause();
        currentAudio.currentTime = 0;
    }

    currentAudio = new Audio(audioPath + "?t=" + new Date().getTime()); // prevent cache
    currentAudio.play();
}


// =====================================
// 🎤 Voice Input (Multilingual)
// =====================================

function startVoice() {

    const recognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)();

    recognition.lang = "hi-IN"; // Hindi + Marathi

    recognition.interimResults = false;

    addMessage("bot", "Listening...");

    recognition.onresult = function(event) {

        const speechText = event.results[0][0].transcript;

        document.getElementById("user-input").value = speechText;

        sendMessage();
    };

    recognition.onerror = function() {
        addMessage("bot", "Voice recognition error.");
    };

    recognition.start();
}

 
// =====================================
// New Chat
// =====================================

function newChat() {
    document.getElementById("chat-box").innerHTML = "";
}