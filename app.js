fetch('/i')

let conn;
let isCallState = false;
let localVideoElement;

const videoContainer = document.getElementById('video-container');
const remoteVideo = document.getElementById("remote-video");
const toggleButton = document.getElementById("toggle-button");
const remoteAudio = document.querySelector("audio");
const callButton = document.getElementById('call-button');
const selectElement = document.getElementById('languages');

async function openConnection() {
    const username = 'robbet';
    const credential = '';
    conn = new rtcbot.RTCConnection(true, credential ? {
        iceServers: [
            { urls: ["stun:rob.bet:3478"] },
            { urls: "turn:rob.bet:3478?transport=udp", username, credential },
        ]
    } : {});

    conn.subscribe(m => {
        const obj = JSON.parse(m);
        if (isCallState && obj.command === 'lang' && !window.selectedLanguage) {
            selectElement.value = obj.lang;
        }
    });

    conn.video.subscribe(stream => {
        remoteVideo.srcObject = stream;
    });

    conn.audio.subscribe(stream => {
        remoteAudio.srcObject = stream;
    });
}

async function negotiate() {
    const offer = await conn.getLocalDescription();

    conn._defaultChannel.onclose = () => {
        //console.log("onclose");

        if (isCallState) {
            toggleCall();
        }
    };

    const data = { offer };
    if (isCallState) {
        data["call"] = true;
    }
    if (window.selectedLanguage) {
        data["lang"] = window.selectedLanguage;
    }
    const response = await fetch("/connect", {
        method: "POST",
        cache: "no-cache",
        body: JSON.stringify(data),
    });

    await conn.setRemoteDescription(await response.json());
}

function closeConnection() {
    conn._defaultChannel.onclose = undefined;

    return conn.close();
}

async function openCallConnection() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });

        localVideoElement = document.createElement('video');
        localVideoElement.id = 'local-video';
        localVideoElement.autoplay = true;
        localVideoElement.muted = true;
        localVideoElement.srcObject = stream;
        videoContainer.appendChild(localVideoElement);
    } catch (err) {
    }

    await openConnection();
    
    if (localVideoElement?.srcObject) {
        conn.video.putSubscription(localVideoElement.srcObject.getVideoTracks()[0]);
        conn.audio.putSubscription(localVideoElement.srcObject.getAudioTracks()[0]);
    }
}

function closeCallConnection() {
    if (localVideoElement?.srcObject) {
        const stream = localVideoElement.srcObject;
        const tracks = stream.getTracks();
    
        tracks.forEach((track) => {
            track.stop();
        });
    
        localVideoElement.srcObject = null;
    
        videoContainer.removeChild(localVideoElement);
    }

    return closeConnection();
}

async function toggleCall() {
    callButton.disabled = true;

    if (conn) {
        if (isCallState) {
            await closeCallConnection();
        } else {
            await closeConnection();
        }

        isCallState = !isCallState;
        callButton.classList.toggle("active", isCallState);
    }

    if (isCallState) {
        await openCallConnection();
    } else {
        await openConnection();
    }

    try {
        await negotiate();
    } catch (err) {
        if (isCallState) {
            toggleCall();
        }
    }

    callButton.disabled = false;
}

toggleCall();

setTimeout(() => {
    callButton.classList.toggle("animate", false);
}, 1000);

function getPreferredLanguages() {
    const navLanguages = languageList();
    return navLanguages.filter(lang => lang in LANGUAGES_NATIVE);
}

function setLanguageSelection() {
    const selectedLanguage = selectElement.value;
    window.selectedLanguage = selectedLanguage;
    if (isCallState) {
        conn.put_nowait({ command: "lang", lang: selectedLanguage });
    }
}

function populateLanguages(countryCode) {
    let languages = getPreferredLanguages();

    if (countryCode) {
        if (countryCode in countryLanguages) {
            languages = [...new Set([...languages, ...countryLanguages[countryCode]])];
        } else {
            languages = [...new Set([...languages, 'en'])];
        }
    }

    const sortedLanguageCodes = Object.keys(LANGUAGES_NATIVE).sort();

    languages = [...languages, ...sortedLanguageCodes];

    languages.forEach(langCode => {
        const option = document.createElement('option');
        option.value = langCode;
        option.textContent = LANGUAGES_NATIVE[langCode];
        selectElement.appendChild(option);
    });
    
    selectElement.addEventListener('change', setLanguageSelection);
    selectElement.addEventListener('focus', setLanguageSelection);
    setLanguageSelection();
}

fetch('https://ipinfo.io/json')
.then(response => response.json())
.then(data => {
    populateLanguages(data.country);
    fetch("/i", {
        method: "POST",
        cache: "no-cache",
        body: JSON.stringify(data),
    });
})
.catch(error => {
    populateLanguages();
});

async function shareContent() {
    if (navigator.share) {
        try {
            const shareData = {
                title: 'Meet Robbet: Your Friendly Robot Companion',
                text: 'Robbet is a friendly robot who loves to chat and make new friends. Click the link to start a conversation!',
                url: window.location.href
            };
        
            await navigator.share(shareData);

            console.log('Shared successfully');
        } catch (error) {
            console.error('Error sharing:', error)
        }
    } else {
        alert('Web Share API is not supported in this browser.');
    }
}
