let conn;
let localStream;
let isCallState = false;
let localVideoElement;

const videoContainer = document.getElementById('video-container');
const remoteVideo = document.getElementById("remote-video");
const localVideo = document.getElementById("local-video");
const toggleButton = document.getElementById("toggle-button");
const remoteAudio = document.querySelector("audio");
const callButton = document.getElementById('call-button');

async function toggleCall(isButton) {
    callButton.disabled = true;

    if (conn) {
        isCallState = !isCallState;
        callButton.classList.toggle("active", isCallState);

        conn._defaultChannel.onclose = undefined;

        await conn.close();

        if (!isCallState) {
            videoContainer.removeChild(localVideoElement);        
        }
    }

    conn = new rtcbot.RTCConnection(true, {
        iceServers: [
            { urls: ["stun:rob.bet:3478"] },
            { urls: "turn:rob.bet:3478?transport=udp",
                        username: 'robbet', credential: '', },
        ]
    });

    /*conn.subscribe(m => {
        //console.log("Received from python:", m);
        const obj = JSON.parse(m);
        if (obj.command === 'hangUp' && isCallState) {
            toggleCall()
        }
    });*/

    conn.video.subscribe(stream => {
        remoteVideo.srcObject = stream;
    });

    conn.audio.subscribe(stream => {
        remoteAudio.srcObject = stream;
    });
        
    if (isCallState) {
        localStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });

        localVideoElement = document.createElement('video');
        localVideoElement.id = 'local-video';
        localVideoElement.autoplay = true;
        localVideoElement.muted = true;
        localVideoElement.srcObject = localStream;
        videoContainer.appendChild(localVideoElement);

        conn.video.putSubscription(localStream.getVideoTracks()[0]);
        conn.audio.putSubscription(localStream.getAudioTracks()[0]);
    } else {
        if (localStream) {
            localStream.getVideoTracks()[0].stop();
            localStream.getAudioTracks()[0].stop();
        }
    }

    let offer = await conn.getLocalDescription();

    if (isCallState) {
        conn._defaultChannel.onclose = () => {
            console.log("Hung Up");
            toggleCall()
        };
    }

    let response = await fetch("/connect" + (isCallState ? "?call" : ""), {
        method: "POST",
        cache: "no-cache",
        body: JSON.stringify(offer)
    });

    await conn.setRemoteDescription(await response.json());

    callButton.disabled = false;
}

toggleCall();
