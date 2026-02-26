let player;

function onYouTubeIframeAPIReady() {
    player = new YT.Player('player', {
        height: '100%',
        width: '100%',
        playerVars: {
            modestbranding: 1,
            controls: 1,
            rel: 0
        }
    });
}

function loadVideo(videoId) {
    document.getElementById("player-overlay").style.display = "flex";
    player.loadVideoById(videoId);
}

function closePlayer() {
    document.getElementById("player-overlay").style.display = "none";
    player.stopVideo();
}

document.addEventListener("keydown", function(e) {
    if (e.key === "Escape") {
        closePlayer();
    }
    if (e.key === " ") {
        if (player.getPlayerState() === 1) {
            player.pauseVideo();
        } else {
            player.playVideo();
        }
    }
});