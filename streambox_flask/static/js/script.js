function playVideo(videoId) {
    const player = document.getElementById('player');
    const container = document.getElementById('player-container');

    player.src = `https://www.youtube.com/embed/${videoId}?autoplay=1&rel=0`;
    container.style.display = "flex";
}

function closePlayer() {
    const player = document.getElementById('player');
    const container = document.getElementById('player-container');

    player.src = "";
    container.style.display = "none";
}

// ESC key closes fullscreen
document.addEventListener("keydown", function(event) {
    if (event.key === "Escape") {
        closePlayer();
    }
});