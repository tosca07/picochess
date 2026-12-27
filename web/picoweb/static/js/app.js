// if you don't want the last move of each player side to be "highlighted", set the variable highlight_move to
// HIGHLIGHT_OFF
const HIGHLIGHT_OFF = 0;
const HIGHLIGHT_ON = 1;
var highlight_move = HIGHLIGHT_ON;

const NAG_NULL = 0;
const NAG_GOOD_MOVE = 1;
//"""A good move. Can also be indicated by ``!`` in PGN notation."""
const NAG_MISTAKE = 2;
//"""A mistake. Can also be indicated by ``?`` in PGN notation."""
const NAG_BRILLIANT_MOVE = 3;
//"""A brilliant move. Can also be indicated by ``!!`` in PGN notation."""
const NAG_BLUNDER = 4;
//"""A blunder. Can also be indicated by ``??`` in PGN notation."""
const NAG_SPECULATIVE_MOVE = 5;
//"""A speculative move. Can also be indicated by ``!?`` in PGN notation."""
const NAG_DUBIOUS_MOVE = 6;
//"""A dubious move. Can also be indicated by ``?!`` in PGN notation."""

var simpleNags = {
    '1': '!',
    '2': '?',
    '3': '!!',
    '4': '??',
    '5': '!?',
    '6': '?!',
    '7': '&#9633',
    '8': '&#9632',
    '11': '=',
    '13': '&infin;',
    '14': '&#10866',
    '15': '&#10865',
    '16': '&plusmn;',
    '17': '&#8723',
    '18': '&#43; &minus;',
    '19': '&minus; &#43;',
    '36': '&rarr;',
    '142': '&#8979',
    '146': 'N'
};
var webAudioMode = "off";
if (typeof window !== "undefined" && window.picoWebConfig) {
    if (window.picoWebConfig.webAudioBackend === true) {
        webAudioMode = "backend";
    } else if (window.picoWebConfig.webSpeech !== false) {
        webAudioMode = "tts";
    }
}

function isLocalWebClient() {
    const hostname = String(location.hostname || '').toLowerCase();
    return hostname === '127.0.0.1' || hostname === 'localhost' || hostname === '::1' || hostname === '[::1]';
}

function updateWebAudioMuteButtonVisibility() {
    const isRemoteClient = !isLocalWebClient();
    document.documentElement.classList.toggle('is-remote-web-client', isRemoteClient);
    document.documentElement.classList.toggle('is-local-web-client', !isRemoteClient);
    const pgnActions = $('#clockPgnActions');
    if (isRemoteClient) {
        pgnActions.addClass('is-visible').css('display', '');
    } else {
        pgnActions.removeClass('is-visible').css('display', 'none');
    }

    const muteButton = $('#btn-mute');
    if (!isRemoteClient || webAudioMode === "off") {
        muteButton.hide();
    } else {
        muteButton.addClass('is-muted is-visible').show();
    }
}

function isBrowserSpeechAllowed() {
    if (window.picoWebConfig && Object.prototype.hasOwnProperty.call(window.picoWebConfig, 'webSpeechFallback')) {
        return window.picoWebConfig.webSpeechFallback !== false;
    }
    return !(window.picoWebConfig && window.picoWebConfig.webSpeech === false);
}

function applyWebAudioBackendRemote(enabled) {
    window.picoWebConfig = window.picoWebConfig || {};
    window.picoWebConfig.webAudioBackend = Boolean(enabled) && !isLocalWebClient();

    if (window.picoWebConfig.webAudioBackend === true) {
        webAudioMode = "backend";
    } else if (isBrowserSpeechAllowed()) {
        webAudioMode = "tts";
    } else {
        webAudioMode = "off";
    }

    if (webAudioMode !== "backend") {
        stopBackendAudioPlayback();
    }
    setSpeechMuted(true);
    updateWebAudioMuteButtonVisibility();

    if (window.updatePicoSystemAudioState) {
        window.updatePicoSystemAudioState();
    }
}

// 3check variant support
var currentVariant = "chess";

function updateCheckCounters(variant, checks) {
    var checkCounters = document.getElementById('checkCounters');
    if (!checkCounters) return;

    // Track current variant for all variant types
    if (variant) {
        currentVariant = variant;
    }

    if (variant === '3check' && checks) {
        document.getElementById('whiteChecks').textContent = (3 - checks.white); // checks delivered by White
        document.getElementById('blackChecks').textContent = (3 - checks.black); // checks delivered by Black
        checkCounters.style.display = 'flex';
    } else {
        checkCounters.style.display = 'none';
    }
}

// Speech/audio toggles for the web client.
var speechMuted = true;
var backendAudioMuted = true;
var backendAudioQueue = [];
var backendAudioPlaying = false;
var backendAudioElement = null;

function isCurrentAudioMuted() {
    if (webAudioMode === "backend") {
        return backendAudioMuted;
    }
    if (webAudioMode === "tts") {
        return speechMuted;
    }
    return true;
}

var speechAvailable = true
if (typeof speechSynthesis === "undefined") {
    speechAvailable = false
}
if (speechAvailable) {
    var myvoice = "";
    var voices = speechSynthesis.getVoices();
    // for Safari we need to pick an English voice explicitly, otherwise the system default is used
    for (i = 0; i < voices.length; i++) {
        if (voices[i].lang == "en-US") {
            myvoice = voices[i];
            break;
        }
    }
}

function talk(text) {
    if (speechAvailable && !speechMuted) {
        var msg = new SpeechSynthesisUtterance(text);
        msg.lang = "en-US";
        if (myvoice != "") {
            msg.voice = myvoice;
        }
        window.speechSynthesis.speak(msg);
    }
}

function stopBackendAudioPlayback() {
    backendAudioQueue = [];
    backendAudioPlaying = false;
    if (backendAudioElement) {
        backendAudioElement.pause();
        backendAudioElement.src = "";
        backendAudioElement = null;
    }
}

function playNextBackendAudio() {
    if (webAudioMode !== "backend" || backendAudioMuted || backendAudioPlaying || backendAudioQueue.length === 0) {
        return;
    }

    var clip = backendAudioQueue.shift();
    if (!clip || !clip.base64) {
        return;
    }

    backendAudioPlaying = true;
    backendAudioElement = new Audio("data:" + (clip.mime_type || "audio/ogg") + ";base64," + clip.base64);
    if (clip.rate && clip.rate > 0) {
        backendAudioElement.playbackRate = clip.rate;
    }
    backendAudioElement.onended = function () {
        backendAudioPlaying = false;
        backendAudioElement = null;
        playNextBackendAudio();
    };
    backendAudioElement.onerror = function () {
        backendAudioPlaying = false;
        backendAudioElement = null;
        playNextBackendAudio();
    };
    var playPromise = backendAudioElement.play();
    if (playPromise && typeof playPromise.catch === "function") {
        playPromise.catch(function () {
            backendAudioPlaying = false;
            backendAudioElement = null;
        });
    }
}

function queueBackendAudio(clip) {
    if (webAudioMode !== "backend" || backendAudioMuted) {
        return;
    }
    backendAudioQueue.push(clip);
    playNextBackendAudio();
}

function setSpeechMuted(muted) {
    var isMuted = !!muted;
    if (webAudioMode === "backend") {
        backendAudioMuted = isMuted;
        if (backendAudioMuted) {
            stopBackendAudioPlayback();
        }
    } else {
        speechMuted = isMuted || webAudioMode !== "tts";
        if (speechMuted && speechAvailable) {
            speechSynthesis.cancel();
        }
    }
    var muteButton = document.getElementById('btn-mute');
    if (muteButton && webAudioMode !== "off") {
        muteButton.classList.toggle('is-muted', isCurrentAudioMuted());
    }
}

talk("Hello, welcome to Picochess!");

function saymove(move, board) {
    var pnames = {
        "p": "pawn",
        "n": "knight",
        "b": "bishop",
        "r": "rook",
        "q": "queen",
        "k": "king",
    };
    talk(pnames[move.piece] + " from " + move.from + " to " + move.to + ".");
    if (move.color == "b") {
        var sidm = "Black";
    } else {
        var sidm = "White";
    }
    if (move.flags.includes("e")) {
        talk("Pawn takes pawn.");
    } else if (move.flags.includes("c")) {
        talk(pnames[move.piece] + " takes " + pnames[move.captured] + ".");
    } else if (move.flags.includes("k")) {
        talk(sidm + " castles kingside.");
    } else if (move.flags.includes("q")) {
        talk(sidm + " castles queenside.");
    }

    if (board.in_checkmate()) {
        talk("Checkmate!");
    } else if (board.in_check()) {
        talk("Check!");
    }
}

const NAG_FORCED_MOVE = 7;
const NAG_SINGULAR_MOVE = 8;
const NAG_WORST_MOVE = 9;
const NAG_DRAWISH_POSITION = 10;
const NAG_QUIET_POSITION = 11;
const NAG_ACTIVE_POSITION = 12;
const NAG_UNCLEAR_POSITION = 13;
const NAG_WHITE_SLIGHT_ADVANTAGE = 14;

// Explicitly initialize engine analysis state to avoid accidental auto-start.
window.analysis = false;
const NAG_BLACK_SLIGHT_ADVANTAGE = 15;

//# TODO: Add more constants for example from
//# https://en.wikipedia.org/wiki/Numeric_Annotation_Glyphs

const NAG_WHITE_MODERATE_COUNTERPLAY = 132;
const NAG_BLACK_MODERATE_COUNTERPLAY = 133;
const NAG_WHITE_DECISIVE_COUNTERPLAY = 134;
const NAG_BLACK_DECISIVE_COUNTERPLAY = 135;
const NAG_WHITE_MODERATE_TIME_PRESSURE = 136;
const NAG_BLACK_MODERATE_TIME_PRESSURE = 137;
const NAG_WHITE_SEVERE_TIME_PRESSURE = 138;
const NAG_BLACK_SEVERE_TIME_PRESSURE = 139;

const START_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';

var boardStatusEl = $('#BoardStatus'),
    dgtClockStatusEl = $('#DGTClockStatus'),
    dgtClockTextEl = $('#DGTClockText'),
    pgnEl = $('#pgn');
moveListEl = $('#moveList')

var gameHistory, fenHash, currentPosition;
const SERVER_NAME = location.hostname
// Opening book and games database servers
const BOOK_SERVER_PREFIX = ''; // same origin
const GAMES_SERVER_PREFIX = 'http://' + SERVER_NAME + ':7778';
var pgnVariationsVisible = false;
var webExploreMode = false;
var webExploreGame = null;
var webExploreMovesActive = false;
var webExploreBoardPolicyInitialized = false;
var livePgnTreeActive = true;
var webHistoryMerged = false;
var webAnalysisSearchActive = false;
var webAnalysisStopRequested = false;
var dgtBoardConnected = false;

function dgtBatteryPresentation(rawBattery, connected) {
    var match = /^(\d+)%$/.exec(String(rawBattery || 'N/A'));
    if (!connected || !match) {
        return {
            percentage: 0,
            text: '—',
            className: '',
            title: connected ? 'DGT battery unavailable' : 'DGT board disconnected'
        };
    }
    var percentage = Math.max(0, Math.min(Number(match[1]), 99));
    return {
        percentage: percentage,
        text: percentage + '%',
        className: percentage <= 10 ? 'footer-battery-low' :
            (percentage <= 20 ? 'footer-battery-medium' : 'footer-battery-good'),
        title: 'DGT battery: ' + percentage + '%'
    };
}

function updateDgtBatteryStatus() {
    var batteryEl = document.getElementById('picoFooterBattery');
    if (!batteryEl) { return; }
    var sysInfo = window._picoSystemInfo || {};
    if (!Object.prototype.hasOwnProperty.call(sysInfo, 'battery')) {
        batteryEl.hidden = true;
        return;
    }
    batteryEl.hidden = false;
    batteryEl.classList.remove('footer-battery-good', 'footer-battery-medium', 'footer-battery-low');
    var batteryText = batteryEl.querySelector('.footer-battery-text');
    var presentation = dgtBatteryPresentation(sysInfo.battery, dgtBoardConnected);
    batteryEl.style.setProperty('--battery-level', presentation.percentage + '%');
    batteryText.textContent = presentation.text;
    batteryEl.title = presentation.title;
    if (presentation.className) {
        batteryEl.classList.add(presentation.className);
    }
}

function updateEboardName(info) {
    var dgtEl = document.getElementById('picoFooterDgt');
    if (dgtEl && typeof info.eboard_name === 'string') {
        dgtEl.textContent = info.eboard_name;
    }
}
var webAnalysisStopReasserted = false;
var webAnalysisPendingRequest = null;

fenHash = {};

currentPosition = {};
currentPosition.fen = START_FEN;

gameHistory = currentPosition;
gameHistory.gameHeader = '';
gameHistory.result = '';
gameHistory.variations = [];

var setupBoardFen = START_FEN;
var dataTableFen = START_FEN;

// web-specific opening book selection (independent from engine)
var webBookList = [];
var webBookStorageKey = 'webBookIndexV3';
var currentWebBookIndex = parseInt(localStorage.getItem(webBookStorageKey)) || 0;
var chessGameType = 0; // 0=Standard ; 1=Chess960
var computerside = ""; // color played by the computer

function removeHighlights() {
    if (highlight_move == HIGHLIGHT_ON) {
        chessground1.set({ lastMove: [] });
    }
}

function highlightBoard(ucimove, play) {
    if (highlight_move == HIGHLIGHT_ON) {
        var move = ucimove.match(/.{2}/g);
        chessground1.set({ lastMove: [move[0], move[1]] });
    }
}

const WEB_ONLY_COMPUTER_ARROW_MS = 400;
var computerMoveArrow = null;
var computerMoveArrowShownAt = 0;
var computerMoveArrowTimer = null;
var lastConfirmedComputerMove = null;

function removeArrow() {
    chessground1.setShapes([]);
    computerMoveArrow = null;
}

function clearComputerMoveArrow() {
    clearTimeout(computerMoveArrowTimer);
    computerMoveArrowTimer = null;
    if (computerMoveArrow !== null) removeArrow();
}

function showComputerMoveArrow(move) {
    _brainHintActive = false;
    highlightBoard(move, 'computer');
    addArrow(move, 'computer');
}

function confirmComputerMoveArrow(move, isLiveUpdate) {
    if (move === lastConfirmedComputerMove) return;
    lastConfirmedComputerMove = move;
    var visibleMs = 0;
    var systemInfo = window._picoSystemInfo || {};
    if (systemInfo.has_board === false && !(webExploreMode && webExploreMovesActive)) {
        if (computerMoveArrow === move) {
            visibleMs = WEB_ONLY_COMPUTER_ARROW_MS - (performance.now() - computerMoveArrowShownAt);
        } else if (isLiveUpdate && !_tutorMoveActive && computerMoveArrowTimer === null) {
            // A live move can be confirmed before its clock/LED notification.
            visibleMs = WEB_ONLY_COMPUTER_ARROW_MS;
        }
    }
    clearComputerMoveArrow();
    if (visibleMs > 0) {
        // The FEN update may have cleared Chessground's drawings. Reapply the
        // arrow for the remaining time without delaying the board position.
        addArrow(move, 'computer');
        computerMoveArrowTimer = setTimeout(clearComputerMoveArrow, visibleMs);
    }
}

var _brainHintActive = false;
var _tutorMoveActive = false;
var _tutorMoveShownAt = 0;
var _tutorMoveMinMs = 0;

function showBrainHint(squares) {
    var shapes = (squares || []).map(function (sq) {
        return { orig: sq, brush: 'green' };
    });
    chessground1.setShapes(shapes);
    computerMoveArrow = null;
    _brainHintActive = shapes.length > 0;
    _tutorMoveActive = false;
    _tutorMoveShownAt = 0;
}

function clearBrainHint() {
    if (_tutorMoveActive) return;
    if (_brainHintActive) {
        chessground1.setShapes([]);
        _brainHintActive = false;
    }
}

function showTutorMove(ucimove, minSecs) {
    var squares = String(ucimove || '').match(/.{2}/g);
    if (!squares || squares.length < 2) return;
    chessground1.setShapes([
        { orig: squares[0], brush: 'green' },
        { orig: squares[1], brush: 'green' }
    ]);
    computerMoveArrow = null;
    _tutorMoveActive = true;
    _brainHintActive = false;
    _tutorMoveShownAt = Date.now();
    _tutorMoveMinMs = (minSecs || 0) * 1000;
}

function addArrow(ucimove, play) {
    var move = ucimove.match(/.{2}/g);
    var brush = 'green';
    if (play === 'computer') {
        brush = 'yellow';
    }
    if (play === 'review') {
        brush = 'blue';
    }
    var shapes = { orig: move[0], dest: move[1], brush: brush };
    chessground1.setShapes([shapes]);
    computerMoveArrow = play === 'computer' ? ucimove : null;
    if (computerMoveArrow !== null) computerMoveArrowShownAt = performance.now();
}

function figurinizeMove(move) {
    if (!move) { return; }
    move = move.replace('N', '<span class="figurine">&#9816;</span>');
    move = move.replace('B', '<span class="figurine">&#9815;</span>');
    move = move.replace('R', '<span class="figurine">&#9814;</span>');
    move = move.replace('K', '<span class="figurine">&#9812;</span>');
    move = move.replace('Q', '<span class="figurine">&#9813;</span>');
    move = move.replace('X', '<span class="figurine">&#9888;</span>'); // error code
    return move;
}

function useLongPgnNotation() {
    return Boolean(window._picoCurrentSettings && window._picoCurrentSettings.notation === 'long');
}

function formatPgnWindowMove(move, board) {
    if (!move || !useLongPgnNotation()) {
        return move ? move.san : '';
    }

    var flags = move.flags || '';
    var suffixMatch = (move.san || '').match(/[+#]+$/);
    var suffix = suffixMatch ? suffixMatch[0] : '';
    if (flags.indexOf(board.FLAGS.KSIDE_CASTLE) > -1 ||
        flags.indexOf(board.FLAGS.QSIDE_CASTLE) > -1) {
        var rank = move.color === board.WHITE ? '1' : '8';
        var destination = flags.indexOf(board.FLAGS.KSIDE_CASTLE) > -1 ? 'g' + rank : 'c' + rank;
        return move.from + '-' + destination + suffix;
    }

    var formatted = move.piece === board.PAWN ? '' : move.piece.toUpperCase();
    formatted += move.from;
    if (flags.indexOf(board.FLAGS.CAPTURE) > -1 || flags.indexOf(board.FLAGS.EP_CAPTURE) > -1) {
        formatted += 'x';
    } else {
        formatted += '-';
    }
    formatted += move.to;
    if (flags.indexOf(board.FLAGS.PROMOTION) > -1 && move.promotion) {
        formatted += '=' + move.promotion.toUpperCase();
    }
    return formatted + suffix;
}

function isLightTheme() {
    var bgcolor = $('body').css("background-color")
    const [r, g, b, a] = bgcolor.match(/[\d\.]+/g).map(Number);
    return r > 127 && g > 127 && b > 127;
}

function updateBookHeader(book) {
    if (!book) {
        return;
    }
    var label = (book.label || '').trim();
    var file = (book.file || '').trim();

    if (!label && file) {
        var parts = file.split(/[\\/]/);
        label = parts[parts.length - 1].replace(/\.bin$/i, '');
    }
    if (!label) {
        label = 'No book';
    }

    $('#currentBookName').text(label);
    $('#currentBookContainer').removeClass('d-none');
}

function loadWebBookList() {
    $.getJSON('/book', { action: 'get_book_list' }, function (data) {
        if (data && data.books) {
            webBookList = data.books;
            var storedIndex = parseInt(localStorage.getItem(webBookStorageKey));
            if (Number.isFinite(storedIndex) && storedIndex >= 0 && storedIndex < webBookList.length) {
                currentWebBookIndex = storedIndex;
            } else if (typeof data.current_index === 'number') {
                currentWebBookIndex = data.current_index;
            } else {
                currentWebBookIndex = 0;
            }
            localStorage.setItem(webBookStorageKey, currentWebBookIndex);
            if (webBookList.length) {
                updateBookHeader(webBookList[currentWebBookIndex]);
            }
            bookDataTable.ajax.reload();
        }
    });
}

function selectWebBook(index) {
    if (!webBookList.length) { return; }
    var nextIndex = Math.max(0, Math.min(parseInt(index, 10) || 0, webBookList.length - 1));
    currentWebBookIndex = nextIndex;
    localStorage.setItem(webBookStorageKey, currentWebBookIndex);
    return $.getJSON('/book',
        { action: 'set_book_index', index: nextIndex },
        function (data) {
            if (data && data.book) {
                updateBookHeader(data.book);
            } else if (webBookList.length) {
                updateBookHeader(webBookList[nextIndex]);
            }
            bookDataTable.ajax.reload();
        }
    );
}

var bookDataTable = $('#BookTable').DataTable({
    'processing': false,
    'paging': false,
    'info': false,
    'searching': false,
    'order': [
        [1, 'desc']
    ],
    'columnDefs': [{
        className: 'dt-center zero-border-right bookMoves',
        'targets': 0
    }, {
        className: 'dt-right zero-border-right',
        'targets': 1
    }],
    'ajax': {
        'url': BOOK_SERVER_PREFIX + '/book',
        'dataSrc': function (json) {
            if (json && json.book) {
                updateBookHeader(json.book);
            }
            return (json && json.data) ? json.data : [];
        },
        'data': function (d) {
            d.action = 'get_book_moves';
            d.fen = dataTableFen;
            d.book_index = currentWebBookIndex;
        },
        'error': function (xhr, error, thrown) {
            // Silenciar errores de conexión a servidor de libros
        }
    },
    'columns': [
        {
            data: 'move',
            render: function (data, type, row) {
                if (currentPosition) {
                    var tmp_board = new Chess(currentPosition.fen, chessGameType);
                    move = tmp_board.move({ from: data.slice(0, 2), to: data.slice(2, 4), promotion: data.slice(4) });
                    if (move) {
                        return figurinizeMove(move.san);
                    }
                }
                return data;
            }
        },
        { data: 'count', render: $.fn.dataTable.render.number(',', '.') },
        {
            data: 'draws',
            render: function (data, type, row) { return "" },
            createdCell: function (td, cellData, rowData, row, col) {
                var canvas = jQuery("<canvas id=\"white_draws_black\"></canvas>");
                canvas.appendTo(jQuery(td));

                ctx = $(canvas).get(0).getContext("2d");
                ctx.fillStyle = '#bfbfbf'; // border color for dark theme
                if (isLightTheme()) {
                    // border color for light theme
                    ctx.fillStyle = '#4f4f4f';
                }
                ctx.fillRect(0, 0, 300, 150); // border
                var height = 130;
                var maxWidth = 298;
                var top = 10
                whiteWins = rowData['whitewins']
                whiteWidth = maxWidth * whiteWins / 100;
                ctx.fillStyle = '#ffffff';
                ctx.fillRect(1, top, whiteWidth, height); // white wins
                draws = cellData;
                if ((100 - whiteWins - draws) == 1) { // take care of rounding errors
                    draws++;
                }
                drawsWidth = maxWidth * draws / 100;
                ctx.fillStyle = '#bfbfbf';
                ctx.fillRect(whiteWidth + 1, top, drawsWidth, height); // draws
                ctx.fillStyle = '#000000';
                ctx.fillRect(whiteWidth + drawsWidth + 1, top, maxWidth - whiteWidth - drawsWidth, height); // black wins
            },
        },
    ]
});

var gameDataTable = $('#GameTable').DataTable({
    'processing': false,
    'paging': false,
    'info': false,
    'searching': false,
    'ordering': false,
    'select': { items: 'row', style: 'single', toggleable: false },
    'columnDefs': [{
        className: 'result',
        'targets': 2
    }],
    'ajax': {
        'url': GAMES_SERVER_PREFIX + '/query',
        'dataSrc': 'data',
        'data': function (d) {
            d.action = 'get_games';
            d.fen = dataTableFen;
        },
        'error': function (xhr, error, thrown) {
            // Silenciar errores de conexión a servidores auxiliares
        }
    },
    'columns': [
        { data: 'white', render: $.fn.dataTable.render.text() },
        { data: 'black', render: $.fn.dataTable.render.text() },
        { data: 'result', render: function (data, type, row) { return escapeHtml(data.replace('1/2-1/2', '\u00BD')); } },
        { data: 'event', render: $.fn.dataTable.render.text() }
    ]
});

gameDataTable.on('select', function (e, dt, type, indexes) {
    var data = gameDataTable.rows(indexes).data().pluck('pgn')[0].split("\n");
    loadGame(data, { livePgnTree: false });
    updateStatus();
    removeHighlights();
});

function createPositionGamePointer() {
    var tmpGame;

    if (currentPosition && currentPosition.fen) {
        tmpGame = new Chess(currentPosition.fen, chessGameType);
    }
    else {
        tmpGame = new Chess(setupBoardFen, chessGameType);
    }
    return tmpGame;
}

// do not pick up pieces if the game is over
// only pick up pieces for the side to move
function createGamePointer() {
    if (webExploreMode && webExploreGame) {
        return new Chess(webExploreGame.fen(), chessGameType);
    }
    return createPositionGamePointer();
}

function isCurrentPicoLivePosition() {
    if (!currentPosition) {
        return false;
    }
    if (!fenHash || !fenHash.last) {
        return true;
    }
    return currentPosition === fenHash.last || currentPosition.fen === fenHash.last.fen;
}

function isLiveMoveEntryPosition() {
    return livePgnTreeActive && isCurrentPicoLivePosition();
}

function isPicoGameActive() {
    var sysInfo = window._picoSystemInfo || {};
    return Object.prototype.hasOwnProperty.call(sysInfo, 'game_started') && Boolean(sysInfo.game_started);
}

function isWebBoardMoveEntryRelevant() {
    var sysInfo = window._picoSystemInfo || {};
    if (!Object.prototype.hasOwnProperty.call(sysInfo, 'has_board')) {
        return false;
    }
    return !sysInfo.has_board || sysInfo.interaction_mode === 'remote';
}

function updateSyncButtonAttention() {
    var btn = document.getElementById('DgtSyncBtn');
    if (!btn) {
        return;
    }
    var needsSync = isPicoGameActive()
        && isWebBoardMoveEntryRelevant()
        && (webExploreMode || !isLiveMoveEntryPosition());
    btn.classList.toggle('sync-attention', needsSync);
    btn.title = needsSync ? 'Sync with live game' : 'Sync with DGT board';
    btn.setAttribute('aria-label', btn.title);
}

function setLivePgnTreeActive(active) {
    livePgnTreeActive = Boolean(active);
    updateSyncButtonAttention();
}

function syncToCurrentPicoLivePosition() {
    if (fenHash && fenHash.last) {
        currentPosition = fenHash.last;
        return true;
    }
    return false;
}

function shouldAutoExploreWebClientAction() {
    var psi = window._picoSystemInfo || {};
    return !!psi.has_board && psi.interaction_mode !== 'remote';
}

function canSubmitWebBoardMove(movingColor) {
    var psi = window._picoSystemInfo || {};
    if (!isLiveMoveEntryPosition() || !Object.prototype.hasOwnProperty.call(psi, 'has_board')) {
        return false;
    }
    if (!psi.has_board) {
        return true;
    }
    if (psi.interaction_mode === 'remote') {
        var remoteColor = (psi.play_mode === 'user_white') ? 'black' : 'white';
        return movingColor === remoteColor;
    }
    return false;
}

function shouldAutoExplorePgnSelection() {
    // PGN navigation is review-only. Keep Explore explicit so browser-side
    // moves and Web Stockfish analysis cannot start from a move-list click.
    return false;
}

function updateWebExploreButton() {
    var btn = document.getElementById('webExploreToggleBtn');
    if (!btn) {
        return;
    }
    btn.textContent = webExploreMode ? 'ON' : 'OFF';
    btn.classList.toggle('btn-warning', webExploreMode);
    btn.classList.toggle('btn-primary', !webExploreMode);
    btn.setAttribute(
        'aria-pressed',
        webExploreMode ? 'true' : 'false'
    );
    updateSyncButtonAttention();
}


function fenWithoutEnPassant(fen) {
    var fields = String(fen || '').trim().split(/\s+/);
    if (fields.length !== 6) {
        return String(fen || '').trim();
    }
    fields[3] = '-';
    return fields.join(' ');
}

function findPositionByFen(fen) {
    if (!fenHash || !fen) {
        return null;
    }
    if (fenHash[fen]) {
        return fenHash[fen];
    }

    // chess.js records the target square after every double pawn move, while
    // python-chess omits it when no legal en-passant capture exists. Treat
    // those serializations as the same position without weakening the other
    // FEN fields used to identify the selected historical node.
    var comparableFen = fenWithoutEnPassant(fen);
    for (var key in fenHash) {
        if (!Object.prototype.hasOwnProperty.call(fenHash, key)) {
            continue;
        }
        var node = fenHash[key];
        if (node && node.fen && fenWithoutEnPassant(node.fen) === comparableFen) {
            return node;
        }
    }
    return null;
}

function setWebExploreMode(enabled, redraw) {
    enabled = Boolean(enabled);
    if (enabled) {
        if (!webExploreMode || !webExploreGame) {
            webExploreGame = createPositionGamePointer();
        }
        webExploreMode = true;
    } else {
        webExploreMode = false;
        webExploreGame = null;
        webExploreMovesActive = false;
        syncToCurrentPicoLivePosition();
    }
    updateWebExploreButton();
    if (redraw !== false) {
        updateChessGround();
        updateStatus();
    }
}

function startWebExploreFromCurrentPosition(redraw) {
    webExploreGame = createPositionGamePointer();
    webExploreMode = true;
    updateWebExploreButton();
    if (redraw !== false) {
        updateChessGround();
        updateStatus();
    }
}

function startWebExploreFromLivePosition(redraw) {
    syncToCurrentPicoLivePosition();
    startWebExploreFromCurrentPosition(redraw);
}

function syncWebExploreFromCurrentPosition(redraw) {
    if (webExploreMode) {
        startWebExploreFromCurrentPosition(redraw);
    }
}

function startWebExploreFromGame(game, redraw) {
    webExploreGame = new Chess(game.fen(), chessGameType);
    webExploreMode = true;
    updateWebExploreButton();
    if (redraw !== false) {
        updateChessGround();
        updateStatus();
    }
}

function stopWebExploreMode(redraw) {
    if (!webExploreMode && !webExploreGame) {
        return;
    }
    setWebExploreMode(false, redraw);
}

function resetWebExploreForPlayablePosition() {
    if (!shouldAutoExploreWebClientAction()) {
        stopWebExploreMode(false);
    }
}

function toggleWebExploreMode() {
    if (webExploreMode) {
        stopWebExploreMode(false);
        goToDGTFen();
    } else {
        setWebExploreMode(true);
    }
}

function stripFen(fen) {
    var strippedFen = fen.replace(/\//g, '');
    strippedFen = strippedFen.replace(/ /g, '');
    return strippedFen;
}

function isDefinitiveResult(result) {
    result = String(result || '').trim();
    return result === '1-0' || result === '0-1' || result === '1/2-1/2';
}

function shouldAutoExploreLoadedFinishedPgn() {
    var psi = window._picoSystemInfo || {};
    return Boolean(psi.loaded_pgn_finished) && !Boolean(psi.game_started);
}

function applyInitialWebExploreBoardPolicy() {
    if (webExploreBoardPolicyInitialized) {
        return;
    }
    var psi = window._picoSystemInfo || {};
    if (!Object.prototype.hasOwnProperty.call(psi, 'has_board')) {
        return;
    }
    webExploreBoardPolicyInitialized = true;
    if (shouldAutoExploreWebClientAction()) {
        startWebExploreFromLivePosition(false);
    }
}

String.prototype.trim = function () {
    return this.replace(/\s*$/g, '');
};

function WebExporter(columns) {
    this.lines = [];
    this.columns = columns;
    this.current_line = '';
    this.flush_current_line = function () {
        if (this.current_line) {
            this.lines.push(this.current_line.trim());
            this.current_line = '';
        }
    };

    this.write_token = function (token) {
        if (this.columns && this.columns - this.current_line.length < token.length) {
            this.flush_current_line();
        }
        this.current_line += token;
    };

    this.write_line = function (line) {
        this.flush_current_line();
        this.lines.push(line.trim());
    };

    this.start_game = function () { };

    this.end_game = function () {
        this.write_line();
    };

    this.start_headers = function () { };

    this.end_headers = function () {
        this.write_line();
    };

    this.start_variation = function () {
        this.write_token('<span class="gameVariation"> [ ');
    };

    this.end_variation = function () {
        this.write_token(' ] </span>');
    };

    this.put_starting_comment = function (comment) {
        this.put_comment(comment);
    };

    this.put_comment = function (comment) {
        this.write_token('<span class="gameComment"><a href="#" class="comment"> ' + escapeHtml(comment) + ' </a></span>');
    };

    this.put_nags = function (nags) {
        if (nags) {
            nags = nags.sort();

            for (var i = 0; i < nags.length; i++) {
                this.put_nag(nags[i]);
            }
        }
    };

    this.put_nag = function (nag) {
        var int_nag = parseInt(nag);
        if (simpleNags[int_nag]) {
            this.write_token(" " + simpleNags[int_nag] + " ");
        }
        else {
            this.write_token("$" + String(nag) + " ");
        }
    };

    this.put_fullmove_number = function (turn, fullmove_number, variation_start, main_line_start, node) {
        var startsExplore = node && node.explore && !node.previous.explore;
        if (startsExplore) {
            this.write_token('<span class="pgnBoundary" title="Local browser moves">Explore</span> ');
        }
        if (turn === 'w') {
            this.write_token(String(fullmove_number) + ". ");
        }
        else if (main_line_start || startsExplore || (node && node.previous.liveStart)) {
            // Black's number at a boundary stays visible with sidelines hidden.
            this.write_token(String(fullmove_number) + "... ");
        }
        else if (variation_start) {
            this.write_token('<span class="variationResumeMoveNumber">' + String(fullmove_number) + '... </span>');
        }
    };

    this.put_live_start = function () {
        this.write_token('<span class="pgnBoundary" title="Earlier moves are preserved MAME history">Live start</span> ');
    };

    this.put_move = function (board, m, node) {
        var moveClass = node && node.explore ? ' exploreMove' : '';
        if (m.variant_fen) {
            var variant_fen_id = stripFen(m.variant_fen);
            this.write_token('<span class="gameMove' + m.variant_fullmove + moveClass + '"><a href="#" class="fen" data-fen="' + m.variant_fen + '" id="' + variant_fen_id + '"> ' + figurinizeMove(m.san) + ' </a></span>');
            return;
        }
        var old_fen = board.fen();
        var tmp_board = new Chess(old_fen, chessGameType);
        var out_move = tmp_board.move(m);
        var fen = tmp_board.fen();
        var stripped_fen = stripFen(fen);
        var display_move;
        if (!out_move) {
            console.warn('put_move error');
            console.log(board.ascii());
            console.log(board.moves());
            console.log(tmp_board.ascii());
            console.log(m);
            display_move = 'X' + m.from + m.to;
        } else {
            display_move = formatPgnWindowMove(out_move, tmp_board);
        }
        this.write_token('<span class="gameMove' + (board.fullmove_number) + moveClass + '"><a href="#" class="fen" data-fen="' + fen + '" id="' + stripped_fen + '"> ' + figurinizeMove(display_move) + ' </a></span>');
    };

    this.put_result = function (result) {
        this.write_token(result + " ");
    };

    // toString override
    this.toString = function () {
        if (this.current_line) {
            var tmp_lines = this.lines.slice(0);
            tmp_lines.push(this.current_line.trim());

            return tmp_lines.join("\n").trim();
        }
        else {
            return this.lines.join("\n").trim();
        }
    };
}

function PgnExporter(columns) {
    this.lines = [];
    this.columns = columns;
    this.current_line = "";
    this.flush_current_line = function () {
        if (this.current_line) {
            this.lines.push(this.current_line.trim());
            this.current_line = "";
        }
    };

    this.write_token = function (token) {
        if (this.columns && this.columns - this.current_line.length < token.length) {
            this.flush_current_line();
        }
        this.current_line += token;
    };

    this.write_line = function (line) {
        this.flush_current_line();
        this.lines.push(line.trim());
    };

    this.start_game = function () { };

    this.end_game = function () {
        this.write_line();
    };

    this.start_headers = function () { };

    this.put_header = function (tagname, tagvalue) {
        this.write_line("[{0} \"{1}\"]".format(tagname, tagvalue));
    };

    this.end_headers = function () {
        this.write_line();
    };

    this.start_variation = function () {
        this.write_token("( ");
    };

    this.end_variation = function () {
        this.write_token(") ");
    };

    this.put_starting_comment = function (comment) {
        this.put_comment(comment);
    };

    this.put_comment = function (comment) {
        this.write_token("{ " + comment.replace("}", "").trim() + " } ");
    };

    this.put_nags = function (nags) {
        if (nags) {
            nags = nags.sort();

            for (var i = 0; i < nags.length; i++) {
                this.put_nag(nags[i]);
            }
        }
    };

    this.put_nag = function (nag) {
        this.write_token("$" + String(nag) + " ");
    };

    this.put_fullmove_number = function (turn, fullmove_number, variation_start) {
        if (turn === 'w') {
            this.write_token(String(fullmove_number) + ". ");
        }
        else if (variation_start) {
            this.write_token(String(fullmove_number) + "... ");
        }
    };

    this.put_move = function (board, m) {
        if (m.variant_fen) {
            this.write_token(m.san + " ");
            return;
        }
        var tmp_board = new Chess(board.fen(), chessGameType);
        var out_move = tmp_board.move(m);
        if (!out_move) {
            console.warn('put_move error');
            console.log(tmp_board.ascii());
            console.log(m);
            out_move = { 'san': 'X' + m.from + m.to };
        }
        this.write_token(out_move.san + " ");
    };

    this.put_result = function (result) {
        this.write_token(result + " ");
    };

    // toString override
    this.toString = function () {
        if (this.current_line) {
            var tmp_lines = this.lines.slice(0);
            tmp_lines.push(this.current_line.trim());

            return tmp_lines.join("\n").trim();
        }
        else {
            return this.lines.join("\n").trim();
        }
    };
}

function exportGame(root_node, exporter, include_comments, include_variations, _board, _after_variation) {
    if (_board === undefined) {
        _board = new Chess(root_node.fen, chessGameType);
    }

    var fenFields = _board.fen().split(/\s+/);
    _board.fullmove_number = parseInt(fenFields[5], 10) || 1;

    // Keep the fullmove counter from the root FEN. Relative tree indexes start
    // at one for both colors and therefore cannot supply PGN move numbers for
    // a custom root, especially when Black is first to move.
    if (root_node.variations && root_node.variations.length > 0) {
        var main_variation = root_node.variations[0];
        var move_turn = main_variation.move.variant_turn || _board.turn();
        var move_number = main_variation.move.variant_fullmove || _board.fullmove_number;
        var startsWithBlack = !root_node.previous && move_turn === 'b';
        exporter.put_fullmove_number(move_turn, move_number, _after_variation || startsWithBlack, startsWithBlack, main_variation);
        exporter.put_move(_board, main_variation.move, main_variation);
        if (include_comments) {
            exporter.put_nags(main_variation.nags);
            // append comment
            if (main_variation.comment) {
                exporter.put_comment(main_variation.comment);
            }
        }
    }

    // Then export sidelines.
    if (include_variations && root_node.variations) {
        for (var j = 1; j < root_node.variations.length; j++) {
            var variation = root_node.variations[j];
            exporter.start_variation();

            if (include_comments && variation.starting_comment) {
                exporter.put_starting_comment(variation.starting_comment);
            }
            exporter.put_fullmove_number(_board.turn(), _board.fullmove_number, true, false, variation);

            exporter.put_move(_board, variation.move, variation);

            if (include_comments) {
                // Append NAGs.
                exporter.put_nags(variation.nags);

                // Append the comment.
                if (variation.comment) {
                    exporter.put_comment(variation.comment);
                }
            }
            // Recursively append the next moves.
            _board.move(variation.move);
            exportGame(variation, exporter, include_comments, include_variations, _board, false);
            _board.undo();

            // End variation.
            exporter.end_variation();
        }
    }

    // The mainline is continued last.
    if (root_node.variations && root_node.variations.length > 0) {
        main_variation = root_node.variations[0];
        if (main_variation.liveStart && exporter.put_live_start) {
            exporter.put_live_start();
        }

        // Recursively append the next moves.
        var variant_move = Boolean(main_variation.move.variant_fen);
        if (!variant_move) {
            _board.move(main_variation.move);
        }
        _after_variation = (include_variations && (root_node.variations.length > 1));
        exportGame(main_variation, exporter, include_comments, include_variations, _board, _after_variation);
        if (!variant_move) {
            _board.undo();
        }
    }
}

function cloneMainlineToNode(node) {
    var path = [];
    var cursor = node;
    while (cursor && cursor.previous) {
        path.unshift(cursor);
        cursor = cursor.previous;
    }
    var root = {
        fen: (cursor && cursor.fen) || setupBoardFen || START_FEN,
        previous: null,
        variations: []
    };
    var target = root;
    for (var i = 0; i < path.length; i++) {
        var source = path[i];
        var copy = {
            move: source.move,
            previous: target,
            nags: [],
            variations: [],
            half_move_num: source.half_move_num,
            is_mainline: true
        };
        target.variations = [copy];
        target = copy;
    }
    return root;
}

function buildPgnPrefixForNode(node) {
    if (!node) {
        return '';
    }
    var headers = Object.assign({}, gameHistory.originalHeader || {});
    headers.Result = '*';
    if (setupBoardFen && setupBoardFen !== START_FEN) {
        headers.SetUp = '1';
        headers.FEN = setupBoardFen;
    }
    if (chessGameType === 1) {
        headers.Variant = 'Chess960';
    }
    var headerText = getPgnGameHeader(headers);
    var exporter = new PgnExporter();
    var prefixRoot = cloneMainlineToNode(node);
    var startsWithBlack = false;
    try {
        startsWithBlack = new Chess(prefixRoot.fen, chessGameType).turn() === 'b';
    } catch (e) {
        startsWithBlack = false;
    }
    exportGame(prefixRoot, exporter, false, false, undefined, startsWithBlack);
    var moves = exporter.toString().trim();
    return headerText + (moves ? moves + ' ' : '') + '*';
}

function writeVariationTree(dom, gameMoves, gameHistoryEl) {
    $(dom).html(gameHistoryEl.gameHeader + '<div class="gameMoves">' + gameMoves + ' <span class="gameResult">' + escapeHtml(gameHistoryEl.result || '') + '</span></div>');
    bindPgnFenLinks();
    applyPgnVariationVisibility();
}

function refreshPgnMoveWindow() {
    if (!gameHistory) {
        return;
    }
    var exporter = new WebExporter();
    exportGame(gameHistory, exporter, true, true, undefined, false);
    writeVariationTree(pgnEl, exporter.toString(), gameHistory);
}

function bindPgnFenLinks() {
    $('.fen').off('click', goToGameFen).on('click', goToGameFen);
}

function applyPgnVariationVisibility() {
    var pgnNode = document.getElementById('pgn');
    if (pgnNode) {
        pgnNode.classList.toggle('pgn-variations-hidden', !pgnVariationsVisible);
    }
}

function togglePgnVariations() {
    pgnVariationsVisible = !pgnVariationsVisible;
    applyPgnVariationVisibility();
}

// update the board position after the piece snap
// for castling, en passant, pawn promotion
function updateCurrentPosition(move, tmpGame) {
    var foundMove = false;
    if (currentPosition && currentPosition.variations) {
        for (var i = 0; i < currentPosition.variations.length; i++) {
            if (move.san === currentPosition.variations[i].move.san) {
                currentPosition = currentPosition.variations[i];
                foundMove = true;
                break;
            }
        }
    }
    if (!foundMove) {
        var __ret = addNewMove({ 'move': move }, currentPosition, tmpGame.fen());
        currentPosition = __ret.node;
        if (webExploreMode) {
            currentPosition.explore = true;
            gameHistory.hasExploreMoves = true;
        }
        refreshPgnMoveWindow();
    }
}

var updateStatus = function () {
    var status = '';
    bindPgnFenLinks();
    updateSyncButtonAttention();

    var moveColor = 'White';
    var tmpGame = createGamePointer();
    var fen = authoritativeDisplayFen(currentPosition, tmpGame, webExploreMode && !!webExploreGame);

    var strippedFen = stripFen(fen);

    // squares for dark mode
    var whiteSquare = 'fa-square-o'
    var blackSquare = 'fa-square'
    if (isLightTheme()) {
        // squares for light mode
        whiteSquare = 'fa-square';
        blackSquare = 'fa-square-o';
    }
    if (tmpGame.turn() === 'b') {
        moveColor = 'Black';
        $('#sidetomove').html("<i class=\"fa " + whiteSquare + " fa-lg\"></i>");
    }
    else {
        $('#sidetomove').html("<i class=\"fa " + blackSquare + " fa-lg\"></i>");
    }

    // checkmate?
    if (tmpGame.in_checkmate() === true) {
        status = moveColor + ' (mate)';
    }
    // draw?
    else if (tmpGame.in_draw() === true) {
        status = moveColor + ' (draw)';
    }
    // game still on
    else {
        status = moveColor;
        // check?
        if (tmpGame.in_check() === true) {
            status += ' (check)';
        }
    }
    if (webExploreMode) {
        status = 'Explore: ' + status;
    }

    boardStatusEl.html(status);
    if (window.analysis === true) {
        analyze(true);
    }

    dataTableFen = fen;


    if ($('#' + strippedFen).length) {
        var element = $('#' + strippedFen);
        $(".fen").each(function () {
            $(this).removeClass('text-warning');
        });
        element.addClass('text-warning');

        // Keep scrolling constrained to the move list and avoid scrolling the whole page on mobile.
        var moveList = document.getElementById('moveList');
        if (moveList) {
            var rowRect = element[0].getBoundingClientRect();
            var listRect = moveList.getBoundingClientRect();
            var margin = 10;
            if (rowRect.top < listRect.top) {
                moveList.scrollTop -= (listRect.top - rowRect.top) + margin;
            } else if (rowRect.bottom > listRect.bottom) {
                moveList.scrollTop += (rowRect.bottom - listRect.bottom) + margin;
            }
        }
    }

    // Skip book and games database lookups for atomic chess — the databases
    // contain standard-chess data and the FEN after explosions will not match.
    if (currentVariant !== 'atomic' && currentVariant !== 'racingkings') {
        bookDataTable.ajax.reload();
        gameDataTable.ajax.reload();
    }
};

function toDests(chess) {
    var dests = {};
    chess.SQUARES.forEach(function (s) {
        var ms = chess.moves({ square: s, verbose: true });
        if (ms.length)
            dests[s] = ms.map(function (m) { return m.to; });
    });
    return dests;
}

function toColor(chess) {
    return (chess.turn() === 'w') ? 'white' : 'black';
}

var onSnapEnd = async function (source, target) {
    var tmpGame = createGamePointer();
    var movingColor = toColor(tmpGame);

    if (!currentPosition) {
        currentPosition = {};
        currentPosition.fen = tmpGame.fen();
        gameHistory = currentPosition;
        gameHistory.gameHeader = '<h4>Player (-) vs Player (-)</h4><h5>Board game</h5>';
        gameHistory.result = '*';
    }

    if (!webExploreMode && !isCurrentPicoLivePosition()) {
        updateChessGround();
        updateStatus();
        return;
    }

    var move = await getMove(tmpGame, source, target);
    if (!move) {
        updateChessGround();
        return;
    }

    if (webExploreMode) {
        // Keep disposable browser moves in the navigable PGN tree too.
        webExploreMovesActive = true;
        updateCurrentPosition(move, tmpGame);
        startWebExploreFromGame(tmpGame, false);
        updateChessGround();
        updateStatus();
        return;
    }

    if (!canSubmitWebBoardMove(movingColor)) {
        updateChessGround();
        updateStatus();
        return;
    }

    stopAnalysis();
    updateCurrentPosition(move, tmpGame);
    updateChessGround();
    $.post('/channel', {
        action: 'move', fen: currentPosition.fen, source: source, target: target,
        promotion: move.promotion ? move.promotion : ''
    }, function (data) { });
    updateStatus();
};

async function promotionDialog(ucimove) {
    var move = ucimove.match(/.{2}/g);
    var source = move[0];
    var target = move[1];

    var tmpGame = createGamePointer();
    var move = await getMove(tmpGame, source, target);
    if (move !== null) {
        $.post('/channel', {
            action: 'promotion', fen: currentPosition.fen, source: source, target: target,
            promotion: move.promotion ? move.promotion : ''
        }, function (data) { });
    }
}

async function getMove(game, source, target) {
    let promotion = null
    if (isPromotion(game.get(source), target)) {
        chessground1.set({ animation: { enabled: false } })
        promotion = await getUserPromotion(target)
        chessground1.set({ animation: { enabled: true } })
    }

    return game.move({
        from: source,
        to: target,
        promotion: promotion
    });
}

function authoritativeDisplayFen(position, fallbackGame, exploring) {
    // Browser Explore follows its own disposable game, while the server FEN
    // describes only the live backend position.
    if (exploring) {
        return fallbackGame.fen();
    }
    return position && position.fen ? position.fen : fallbackGame.fen();
}

function chessgroundNeedsFenUpdate(currentFen, displayFen) {
    var displayBoardFen = (displayFen || '').split(' ')[0];
    return currentFen !== displayBoardFen;
}

function updateChessGround() {
    var tmpGame = createGamePointer();
    // Terminal variant positions can be invalid under standard chess rules.
    // For example, Atomic has no losing king after it explodes. Chess.js then
    // falls back to its starting position, while Chessground can display the
    // authoritative server FEN directly.
    var displayFen = authoritativeDisplayFen(currentPosition, tmpGame, webExploreMode && !!webExploreGame);
    var turnColor = toColor(tmpGame);
    var movableColor;

    if (webExploreMode) {
        movableColor = turnColor;
    } else if (canSubmitWebBoardMove(turnColor)) {
        // NOEBOARD and REMOTE mode use the web board as a real move-entry surface.
        movableColor = turnColor;
    } else {
        // Physical eboard users need Explore ON before browser-side moves are playable.
        movableColor = 'none';
    }

    var boardConfig = {
        turnColor: turnColor,
        movable: {
            color: movableColor,
            dests: (movableColor === 'none') ? {} : toDests(tmpGame)
        }
    };
    // Chessground clears drawable shapes whenever a FEN is supplied, even if
    // that FEN describes the position it already displays.  SystemInfo events
    // (for example a battery update) still need to refresh move authority, but
    // must not erase an announced engine-move arrow.
    if (chessgroundNeedsFenUpdate(chessground1.getFen(), displayFen)) {
        boardConfig.fen = displayFen;
    }
    chessground1.set(boardConfig);
}

function playOtherSide() {
    return onSnapEnd;
}

var cfg3 = {
    movable: {
        color: 'white',
        free: false,
        dests: toDests(Chess())
    }
};

var chessground1 = new Chessground(document.getElementById('board'), cfg3);

const showArtworkButton = document.getElementById('showArtworkBtn');

function updateShowArtworkButton() {
    if (!showArtworkButton) return;
    const info = window._picoSystemInfo || {};
    showArtworkButton.hidden = !(isLocalWebClient() &&
        info.is_mame === true && info.rdisplay === true);
}

function showCurrentArtwork() {
    $.post('/channel', { action: 'show_artwork' });
}

if (showArtworkButton) {
    showArtworkButton.addEventListener('click', showCurrentArtwork);
}

// Observe the pointer independently of Chessground's legal move destinations.
// Either colour can request artwork, including while the engine is thinking.
function installArtworkGesture(board, ground) {
    let drag = null;
    function enabled() {
        const info = window._picoSystemInfo || {};
        return isLocalWebClient() && info.has_board === false && info.is_mame &&
            !webExploreMode && isLiveMoveEntryPosition();
    }
    function square(e) {
        return ground.getKeyAtDomPos([e.clientX, e.clientY]);
    }
    function cancel() { drag = null; }
    window.addEventListener('pointerdown', function (e) {
        cancel();
        if (!e.isPrimary || e.button !== 0 || !board.contains(e.target) || !enabled()) return;
        const origin = square(e);
        if (!ground.state.pieces[origin]) return;
        drag = {
            id: e.pointerId, origin, fen: ground.getFen(),
            x: e.clientX, y: e.clientY, start: e.timeStamp,
            distance: ground.state.dom.bounds().width / 8, moved: false
        };
    }, true);
    window.addEventListener('pointermove', function (e) {
        if (!drag || e.pointerId !== drag.id) return;
        if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) >= drag.distance) drag.moved = true;
    }, true);
    window.addEventListener('pointerup', function (e) {
        const candidate = drag;
        cancel();
        if (!candidate || candidate.id !== e.pointerId || !candidate.moved ||
            e.timeStamp - candidate.start > 3000 || square(e) !== candidate.origin ||
            !enabled() || ground.getFen() !== candidate.fen) return;
        // Clear the pending drag before mouseup/touchend can submit a move.
        ground.cancelMove();
        showCurrentArtwork();
    }, true);
    window.addEventListener('pointercancel', cancel);
    window.addEventListener('blur', cancel);
}

installArtworkGesture(document.getElementById('board'), chessground1);

chessground1.set({
    movable: { events: { after: playOtherSide() } }
});

$(window).resize(function () {
    chessground1.redrawAll();
});

function addNewMove(m, current_position, fen, props) {
    var node = {};
    node.variations = [];

    node.move = m.move;
    node.previous = current_position;
    node.nags = [];
    var parentIsMainline = !current_position || !current_position.previous || Boolean(current_position.is_mainline);
    node.is_mainline = parentIsMainline && (!current_position || !current_position.variations || current_position.variations.length === 0);
    if (props) {
        if (props.comment) {
            node.comment = props.comment;
        }
        if (props.starting_comment) {
            node.starting_comment = props.starting_comment;
        }
    }

    if (current_position && current_position.previous) {
        node.half_move_num = node.previous.half_move_num + 1;
    }
    else {
        node.half_move_num = 1;
    }
    node.fen = fen;
    if ($.isEmptyObject(fenHash)) {
        fenHash['first'] = node.previous;
        node.previous.fen = setupBoardFen;
    }
    fenHash[node.fen] = node;
    if (current_position) {
        if (!current_position.variations) {
            current_position.variations = [];
        }
        current_position.variations.push(node);
    }
    return { node: node, position: current_position };
}

function loadGame(pgn_lines, options) {
    options = options || {};
    webExploreMovesActive = false;
    webHistoryMerged = Boolean(options.historyMerged);
    setLivePgnTreeActive(options.livePgnTree !== false);
    fenHash = {};

    var curr_fen;
    if (currentPosition) {
        curr_fen = currentPosition.fen;
    }
    else {
        curr_fen = START_FEN;
    }

    gameHistory.previous = null;
    currentPosition = {};
    var current_position = currentPosition;
    current_position.historyPrefixPlies = options.historyPrefixPlies;
    gameHistory = current_position;

    var game_body_regex = /(%.*?[\n\r])|(\{[\s\S]*?\})|(\$[0-9]+)|(\()|(\))|(\*|1-0|0-1|1\/2-1\/2)|([NBKRQ]?[a-h]?[1-8]?[\-x]?[a-h][1-8](?:=?[nbrqNBRQ])?[\+]?|--|O-O(?:-O)?|0-0(?:-0)?)|([\?!]{1,2})/g;
    var game_header_regex = /\[([A-Za-z0-9]+)\s+\"(.*)\"\]/;

    var line;
    var parsed_headers = false;
    var game_headers = {};
    var game_body = '';
    for (var j = 0; j < pgn_lines.length; j++) {
        line = pgn_lines[j];
        // Parse headers first, then game body
        if (!parsed_headers) {
            if ((result = game_header_regex.exec(line)) !== null) {
                game_headers[result[1]] = result[2];
            }
            else {
                parsed_headers = true;
            }
        }
        if (parsed_headers) {
            game_body += line + "\n";
        }
    }

    var tmpGame;
    if ('FEN' in game_headers && 'SetUp' in game_headers) {
        if ('Variant' in game_headers && 'Chess960' === game_headers['Variant']) {
            chessGameType = 1; // values from chess960.js
        } else {
            chessGameType = 0;
        }
        tmpGame = new Chess(game_headers['FEN'], chessGameType);
        setupBoardFen = game_headers['FEN'];
    }
    else {
        tmpGame = new Chess();
        setupBoardFen = START_FEN;
        chessGameType = 0;
    }

    // A PGN containing only a custom root position has no move through which
    // addNewMove() can initialize fenHash. Make the root a first-class node so
    // it can still be selected and promoted with Set Pos.
    current_position.fen = setupBoardFen;
    fenHash['first'] = current_position;
    fenHash[setupBoardFen] = current_position;

    var board_stack = [tmpGame];
    var variation_stack = [current_position];
    var last_board_stack_index = 0;
    var last_variation_stack_index = 0;

    var in_variation = false;
    var starting_comment = '';
    var game_result_token;

    var result;
    var lastmove;
    while ((result = game_body_regex.exec(game_body)) !== null) {

        var token = result[0];
        var comment;

        if (token === '1-0' || token === '0-1' || token === '1/2-1/2' || token === '*') {
            game_result_token = token;
        }
        else if (token[0] === '{') {
            last_variation_stack_index = variation_stack.length - 1;

            comment = token.substring(1, token.length - 1);
            comment = comment.replace(/\n|\r/g, " ");

            if (in_variation || !variation_stack[last_variation_stack_index].previous) {
                if (variation_stack[last_variation_stack_index].comment) {
                    variation_stack[last_variation_stack_index].comment = variation_stack[last_variation_stack_index].comment + " " + comment;
                }
                else {
                    variation_stack[last_variation_stack_index].comment = comment;
                }
                comment = undefined;
            }
            else {
                if (starting_comment.length > 0) {
                    comment = starting_comment + " " + comment;
                }
                starting_comment = comment;
                comment = undefined;
            }
        }
        else if (token === '(') {
            last_board_stack_index = board_stack.length - 1;
            last_variation_stack_index = variation_stack.length - 1;

            if (variation_stack[last_variation_stack_index].previous) {
                variation_stack.push(variation_stack[last_variation_stack_index].previous);
                last_variation_stack_index += 1;
                board_stack.push(Chess(variation_stack[last_variation_stack_index].fen));
                in_variation = false;
            }
        }
        else if (token === ')') {
            if (variation_stack.length > 1) {
                variation_stack.pop();
                board_stack.pop();
            }
        }
        else if (token[0] === '$') {
            variation_stack[variation_stack.length - 1].nags.push(token.slice(1));
        }
        else if (token === '?') {
            variation_stack[variation_stack.length - 1].nags.push(NAG_MISTAKE);
        }
        else if (token === '??') {
            variation_stack[variation_stack.length - 1].nags.push(NAG_BLUNDER);
        }
        else if (token === '!') {
            variation_stack[variation_stack.length - 1].nags.push(NAG_GOOD_MOVE);
        }
        else if (token === '!!') {
            variation_stack[variation_stack.length - 1].nags.push(NAG_BRILLIANT_MOVE);
        }
        else if (token === '!?') {
            variation_stack[variation_stack.length - 1].nags.push(NAG_SPECULATIVE_MOVE);
        }
        else if (token === '?!') {
            variation_stack[variation_stack.length - 1].nags.push(NAG_DUBIOUS_MOVE);
        }
        else {
            last_board_stack_index = board_stack.length - 1;
            last_variation_stack_index = variation_stack.length - 1;

            var preparsed_move = token;
            var move = board_stack[last_board_stack_index].move(preparsed_move, { sloppy: true });
            in_variation = true;
            if (move === null) {
                // Variant chess (e.g. atomic): chess.js cannot validate moves
                // that are only legal under variant rules (explosions clear
                // pieces that chess.js still thinks are on the board).  Skip
                // the move so we don't corrupt fenHash; forcePosition() will
                // set the correct board state later.
                console.log('Unparsed move (variant?): ' + preparsed_move);
                console.log('Fen: ' + board_stack[last_board_stack_index].fen());
                continue;
            }

            var props = {};
            if (comment) {
                props.comment = comment;
                comment = undefined;
            }
            if (starting_comment) {
                props.starting_comment = starting_comment;
                starting_comment = '';
            }
            if (variation_stack.length === 1) {
                lastmove = move;
            }

            var __ret = addNewMove({ 'move': move }, variation_stack[last_variation_stack_index], board_stack[last_board_stack_index].fen(), props);
            if (__ret.node.is_mainline && __ret.node.half_move_num === options.historyPrefixPlies) {
                __ret.node.liveStart = true;
            }
            variation_stack[last_variation_stack_index] = __ret.node;
        }
    }
    if (isDefinitiveResult(game_result_token) || !isDefinitiveResult(game_headers['Result'])) {
        game_headers['Result'] = game_result_token || game_headers['Result'] || '*';
    }
    if (options.announceLastMove !== false && lastmove && (computerside == "" || (computerside != "" && lastmove.color != computerside))) {
        var tmp_board = new Chess(currentPosition.fen, chessGameType);
        saymove(lastmove, tmp_board); // announce user move
    }
    fenHash['last'] = fenHash[tmpGame.fen()];

    if (curr_fen === undefined) {
        currentPosition = fenHash['first'];
    }
    else {
        currentPosition = fenHash[curr_fen];
    }
    setHeaders(game_headers);
    bindPgnFenLinks();
    syncWebExploreFromCurrentPosition(false);
}

function applyVariantHistory(history) {
    if (!history || !history.root_fen || !Array.isArray(history.moves)) {
        return false;
    }
    var parsed = gameHistory || {};
    var root = {
        fen: history.root_fen,
        previous: null,
        variations: [],
        gameHeader: parsed.gameHeader,
        result: parsed.result,
        originalHeader: parsed.originalHeader
    };
    gameHistory = root;
    setupBoardFen = history.root_fen;
    fenHash = { first: root };
    fenHash[root.fen] = root;
    var parent = root;
    for (var i = 0; i < history.moves.length; i++) {
        var item = history.moves[i];
        if (!item || !item.fen || !item.uci || !item.san) {
            return false;
        }
        var move = {
            from: item.uci.slice(0, 2),
            to: item.uci.slice(2, 4),
            promotion: item.uci.slice(4) || undefined,
            san: item.san,
            variant_fen: item.fen,
            variant_turn: item.turn,
            variant_fullmove: item.fullmove
        };
        var node = {
            move: move,
            previous: parent,
            variations: [],
            nags: [],
            half_move_num: i + 1,
            fen: item.fen,
            is_mainline: true
        };
        parent.variations = [node];
        parent = node;
        fenHash[node.fen] = node;
    }
    fenHash.last = parent;
    currentPosition = parent;
    var exporter = new WebExporter();
    exportGame(gameHistory, exporter, true, true, undefined, false);
    writeVariationTree(pgnEl, exporter.toString(), gameHistory);
    return true;
}

function loadDgtGame(data, options) {
    options = Object.assign({}, options, { historyPrefixPlies: data.history_prefix_plies });
    loadGame(data.pgn.split("\n"), options);
    applyVariantHistory(data.variant_history);
}

function getFullGame() {
    var gameHeader = getPgnGameHeader(gameHistory.originalHeader);
    if (gameHeader.length <= 1) {
        gameHistory.originalHeader = {
            'White': '*',
            'Black': '*',
            'Event': '?',
            'Site': '?',
            'Date': '?',
            'Round': '?',
            'Result': '*',
            'BlackElo': '-',
            'WhiteElo': '-',
            'Time': '00:00:00'
        };
        gameHeader = getPgnGameHeader(gameHistory.originalHeader);
    }

    var exporter = new PgnExporter();
    exportGame(gameHistory, exporter, true, true, undefined, false);
    var exporterContent = exporter.toString();
    return gameHeader + exporterContent;
}

function getPgnGameHeader(h) {
    var gameHeaderText = '';
    for (var key in h) {
        // hasOwnProperty ensures that inherited properties are not included
        if (h.hasOwnProperty(key)) {
            var value = h[key];
            gameHeaderText += "[" + key + " \"" + value + "\"]\n";
        }
    }
    gameHeaderText += "\n";
    return gameHeaderText;
}

// PGN headers, comments and game-database rows are untrusted text.
function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
        return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
}

function getWebGameHeader(h) {
    var e = escapeHtml;
    var gameHeaderText = '';
    gameHeaderText += '<h4>' + e(h.White) + ' (' + e(h.WhiteElo) + ') vs ' + e(h.Black) + ' (' + e(h.BlackElo) + ')</h4>';
    gameHeaderText += '<h5>' + e(h.Event) + ', ' + e(h.Site) + ' ' + e(h.Date) + '</h5>';
    return gameHeaderText;
}

function download() {
    var content = getFullGame();
    var dl = document.createElement('a');
    dl.setAttribute('href', 'data:text/plain;charset=utf-8,' + encodeURIComponent(content));
    dl.setAttribute('download', 'game.pgn');
    document.body.appendChild(dl);
    dl.click();
}

function newBoard(fen) {
    clearComputerMoveArrow();
    lastConfirmedComputerMove = null;
    webExploreMovesActive = false;
    webHistoryMerged = false;
    setLivePgnTreeActive(true);
    resetWebExploreForPlayablePosition();
    stopAnalysis();

    fenHash = {};
    computerside = "";

    currentPosition = {};
    currentPosition.fen = fen;

    setupBoardFen = fen;
    gameHistory = currentPosition;
    gameHistory.gameHeader = '';
    gameHistory.result = '';
    gameHistory.variations = [];
    syncWebExploreFromCurrentPosition(false);

    updateChessGround();
    updateStatus();
    removeHighlights();
    removeArrow();
}

function clockButton0() {
    $.post('/channel', { action: 'clockbutton', button: 0 }, function (data) { });
}

function setClockMenuActive(active) {
    var switchSidesButton = document.getElementById('clockSwitchSidesBtn');
    var backButton = document.getElementById('clockMenuBackBtn');
    var evaluationButton = document.getElementById('clockEvalBtn');
    var hintButton = document.getElementById('clockHintBtn');
    var forwardButton = document.getElementById('clockMenuForwardBtn');
    var row = document.querySelector('.clock-control-row');
    active = Boolean(active);
    if (switchSidesButton) switchSidesButton.hidden = active;
    if (backButton) backButton.hidden = !active;
    if (row) row.classList.toggle('dgt-clock-menu-active', active);
    if (evaluationButton) {
        var evaluationIcon = evaluationButton.querySelector('.fa');
        if (evaluationIcon) {
            evaluationIcon.classList.toggle('fa-bar-chart-o', !active);
            evaluationIcon.classList.toggle('fa-minus', active);
        }
        evaluationButton.title = active ? 'DGT clock menu previous' : 'Show evaluation';
        evaluationButton.setAttribute('aria-label', evaluationButton.title);
    }
    if (hintButton) {
        var hintIcon = hintButton.querySelector('.fa');
        if (hintIcon) {
            hintIcon.classList.toggle('fa-lightbulb-o', !active);
            hintIcon.classList.toggle('fa-plus', active);
        }
        hintButton.title = active ? 'DGT clock menu next' : 'Show hint';
        hintButton.setAttribute('aria-label', hintButton.title);
    }
    if (forwardButton) {
        var forwardIcon = forwardButton.querySelector('.fa');
        if (forwardIcon) {
            forwardIcon.classList.toggle('fa-bars', !active);
            forwardIcon.classList.toggle('fa-chevron-right', active);
        }
        forwardButton.title = active ? 'DGT clock menu enter or down' : 'Open DGT clock menu';
        forwardButton.setAttribute('aria-label', forwardButton.title);
    }
}

function clockButton1() {
    $.post('/channel', { action: 'clockbutton', button: 1 }, function (data) { });
}

function clockButton2() {
    $.post('/channel', { action: 'clockbutton', button: 2 }, function (data) { });
}

function clockButton3() {
    $.post('/channel', { action: 'clockbutton', button: 3 }, function (data) { });
}

function clockButton4() {
    $.post('/channel', { action: 'clockbutton', button: 4 }, function (data) { });
}

function toggleLeverButton() {
    $('#leverDown').toggle();
    $('#leverUp').toggle();
    var button = 0x40;
    if ($('#leverDown').is(':hidden')) {
        button = -0x40;
    }
    $.post('/channel', { action: 'clockbutton', button: button }, function (data) { });
}

function clockButtonPower() {
    $.post('/channel', { action: 'clockbutton', button: 0x11 }, function (data) { });
}

function clockSwitchSides() {
    $.post('/channel', { action: 'clockbutton', button: 0x40 }, function (data) { });
}

function clockPauseResume() {
    $.post('/channel', { action: 'pause_resume' }, function (data) { });
}

function clockShowEvaluation() {
    clockButton1();
}

function clockShowHint() {
    clockButton3();
}

function goToPosition(fen, options) {
    options = options || {};
    stopAnalysis();
    currentPosition = findPositionByFen(fen);
    if (!currentPosition) {
        return false;
    }
    syncWebExploreFromCurrentPosition(false);
    if (options.redraw !== false) {
        updateChessGround();
        updateStatus();
    }
    return true;
}

function goToGameFen(event) {
    if (event) {
        event.preventDefault();
    }
    var fen = $(this).attr('data-fen');
    var autoExplore = webExploreMode || shouldAutoExplorePgnSelection();
    if (goToPosition(fen, { preserveExplore: autoExplore, redraw: !autoExplore }) && autoExplore) {
        startWebExploreFromCurrentPosition();
    }
    removeHighlights();
    return false;
}

function setPositionFromCurrentPgn() {
    var node = currentPosition;
    if (!node || !node.fen) {
        console.warn('No current PGN position selected');
        return $.Deferred().reject({ responseJSON: { error: 'No PGN position selected' } }).promise();
    }
    var fen = node.fen;
    var pgnPrefix = buildPgnPrefixForNode(node);
    console.log('Setting position to FEN:', fen);
    return $.post('/channel', {
        action: 'set_position',
        fen: fen,
        pgn: pgnPrefix,
        uci960: chessGameType === 1 ? 'true' : 'false'
    }, function (data) {
        console.log('Position set response:', data);
        goToPosition(fen);
        removeHighlights();
    }).fail(function (jqXHR, textStatus, errorThrown) {
        console.error('Error setting position:', textStatus, errorThrown);
    });
}

window.setPicoPositionFromCurrentPgn = setPositionFromCurrentPgn;

function goToStart() {
    removeHighlights();
    stopAnalysis();
    currentPosition = gameHistory;
    syncWebExploreFromCurrentPosition(false);
    updateChessGround();
    updateStatus();
}

function goToEnd() {
    removeHighlights();
    stopAnalysis();
    if (fenHash.last) {
        currentPosition = fenHash.last;
        syncWebExploreFromCurrentPosition(false);
        updateChessGround();
    }
    updateStatus();
}

function goForward() {
    removeHighlights();
    stopAnalysis();
    if (currentPosition && currentPosition.variations[0]) {
        currentPosition = currentPosition.variations[0];
        if (currentPosition) {
            syncWebExploreFromCurrentPosition(false);
            updateChessGround();
        }
    }
    updateStatus();
}

function goBack() {
    removeHighlights();
    stopAnalysis();
    if (currentPosition && currentPosition.previous) {
        currentPosition = currentPosition.previous;
        syncWebExploreFromCurrentPosition(false);
        updateChessGround();
    }
    updateStatus();
}

function boardFlip() {
    chessground1.toggleOrientation();
}

function receive_message(wsevent) {
    console.log("received message: " + wsevent.data);
    var msg_obj = $.parseJSON(wsevent.data);
    console.log(msg_obj.event);
    console.log(msg_obj);
    console.log(' ');
}

function formatEngineOutput(line) {
    if (!line) return null;
    if (line.search('depth') > 0 && line.search('currmove') < 0) {
        var analysis_game = new Chess();
        var start_move_num = 1;
        if (webExploreMode && webExploreGame) {
            analysis_game.load(webExploreGame.fen(), chessGameType);
            start_move_num = getStartMoveNumFromFen(webExploreGame.fen());
        } else if (currentPosition && currentPosition.fen) {
            analysis_game.load(currentPosition.fen, chessGameType);
            start_move_num = getCountPrevMoves(currentPosition) + 1;
        }

        var output = '';
        var tokens = line.split(" ");
        var depth_index = tokens.indexOf('depth') + 1;
        var depth = tokens[depth_index];
        var score_index = tokens.indexOf('score') + 1;

        var multipv_index = tokens.indexOf('multipv');
        var multipv = 0;
        if (multipv_index > -1) {
            multipv = Number(tokens[multipv_index + 1]);
        }

        var token = tokens[score_index];
        var score = '?';
        var rawScore = 0;
        if (token === 'mate') {
            rawScore = parseInt(tokens[score_index + 1]);

            // Para mate, mantener el signo original del motor
            if (analysis_game.turn() === 'b') {
                rawScore *= -1;
            }
            score = '#' + rawScore;
        }
        else if (tokens[score_index + 1]) {
            rawScore = parseInt(tokens[score_index + 1]) / 100.0;

            // Invertir puntuación solo si le toca a las negras
            if (analysis_game.turn() === 'b') {
                rawScore *= -1;
            }
            score = (rawScore > 0 ? '+' : '') + rawScore.toFixed(2);
            if (token === 'lowerbound') {
                score = '>' + score;
            }
            if (token === 'upperbound') {
                score = '<' + score;
            }
        }

        var pv_index = tokens.indexOf('pv') + 1;
        if (pv_index < 1) { return; }

        var pv_out = tokens.slice(pv_index);

        var MAX_PV_MOVES = 8;                        // *** Limita PV max 8 movimientos.
        pv_out = pv_out.slice(0, MAX_PV_MOVES);
        var first_move = pv_out[0];
        for (var i = 0; i < pv_out.length; i++) {
            var from = pv_out[i].slice(0, 2);
            var to = pv_out[i].slice(2, 4);
            var promotion = '';
            if (pv_out[i].length === 5) {
                promotion = pv_out[i][4];
            }
            if (promotion) {
                var mv = analysis_game.move(({ from: from, to: to, promotion: promotion }));
            } else {
                analysis_game.move(({ from: from, to: to }));
            }
        }

        var history = analysis_game.history();
        window.engine_lines['import_pv_' + multipv] = { score: score, depth: depth, line: history };

        var turn_sep = '';
        if (start_move_num % 2 === 0) {
            turn_sep = '..';
        }

        // Determinar clase de puntuacion
        var scoreClass = 'score-display';
        var numericScore = parseFloat(score);
        if (String(score).includes('#')) {
            scoreClass += ' score-mate';
        } else if (numericScore > 0) {
            scoreClass += ' score-positive';
        } else if (numericScore < 0) {
            scoreClass += ' score-negative';
        }

        // Build score/depth HTML. The Web header shows depth once; every PV line
        // uses the same compact score + move layout.
        var scoreHtml = '';
        if (score !== null) {
            scoreHtml = '<span class="' + scoreClass + '">' + score + '</span>';
        }
        var depthHtml = '<span class="depth-display">d' + depth + '</span>';

        // Build PV body HTML
        var bodyHtml = '';
        if (history.length > 0) {
            var firstMoveText = '';
            var tempGame = new Chess();
            if (webExploreMode && webExploreGame) {
                tempGame.load(webExploreGame.fen(), chessGameType);
            } else if (currentPosition && currentPosition.fen) {
                tempGame.load(currentPosition.fen, chessGameType);
            }
            var currentTurn = tempGame.turn();
            var moveNumber = Math.floor((start_move_num + 1) / 2);
            if (currentTurn === 'w') {
                firstMoveText += moveNumber + '. ';
            } else {
                firstMoveText += moveNumber + '... ';
            }
            firstMoveText += figurinizeMove(history[0]);
            bodyHtml += '<span class="first-move">' + firstMoveText + '</span>';
        }
        if (history.length > 1) {
            var continuationText = '';
            var currentMoveNum = start_move_num;
            for (i = 1; i < history.length; ++i) {
                currentMoveNum++;
                if (currentMoveNum % 2 === 1) {
                    continuationText += Math.floor((currentMoveNum + 1) / 2) + '. ';
                }
                continuationText += figurinizeMove(history[i]) + ' ';
            }
            bodyHtml += '<span class="continuation-moves">' + continuationText.trim() + '</span>';
        }

        analysis_game = null;

        // Keep all Web PV lines compact and avoid repeating the Web source
        // headline or depth badge for every MultiPV result.
        output = '<div class="pv-extra-line">';
        output += scoreHtml;
        output += bodyHtml;
        output += '</div>';
        if (multipv === 1) {
            updateEvaluationBar(score);
            return { meta: depthHtml, line: output, pv_index: 1 };
        }
        return { line: output, pv_index: multipv };
    }
    else if (line.search('currmove') < 0 && line.search('time') < 0) {
        return line;
    }
}

// Update vertical evaluation bar (black on top, white on bottom, like Lichess)
// +1.00 = one square shift; 0.00 = 50/50 split at mid-board
function updateEvaluationBar(score) {
    if (!score || score === '?') return;

    var numericScore = 0;
    var isMate = false;

    if (String(score).includes('#')) {
        isMate = true;
        var mateIn = parseInt(score.replace('#', ''));
        numericScore = mateIn > 0 ? 50 : -50;
    } else {
        numericScore = parseFloat(score);
    }

    var fillElement = $('#evaluationFill');

    var blackPct;
    if (isMate) {
        blackPct = numericScore > 0 ? 0 : 100;
    } else {
        numericScore = Math.max(-8, Math.min(8, numericScore));
        // Each pawn = 1/8 of bar height; 0.00 → 50%, +8 → 0%, -8 → 100%
        blackPct = (4 - numericScore) / 8 * 100;
    }

    fillElement.css('height', blackPct + '%');

    // Show numeric score as tooltip and small label
    var scoreText = String(score);
    var barEl = document.getElementById('evaluationBar');
    var valEl = document.getElementById('evaluationValue');
    if (barEl) {
        barEl.setAttribute('title', scoreText);
        barEl.setAttribute('aria-valuenow', isMate ? (numericScore > 0 ? 8 : -8) : numericScore);
        barEl.setAttribute('aria-valuetext', scoreText);
    }
    if (valEl) valEl.textContent = scoreText;
}

function multiPvIncrease() {
    if (isLocalWebClient()) {
        window.multipv = 1;
        updateSF18PmButtons();
        return;
    }

    window.multipv += 1;

    if (window.analysis) {
        // stopAnalysis() terminates the Worker and recreates pv_2..pv_N containers,
        // then analyze(true) creates a fresh Worker and restarts with new multipv.
        stopAnalysis();
        analyze(true);
    } else {
        var new_div_str = "<div id=\"pv_" + window.multipv + "\" class=\"pv-container\"></div>";
        $("#pv_output").append(new_div_str);
    }

    updateSF18PmButtons();
}

function multiPvDecrease() {
    if (isLocalWebClient()) {
        window.multipv = 1;
        updateSF18PmButtons();
        return;
    }

    if (window.multipv > 1) {
        window.multipv -= 1;

        if (window.analysis) {
            stopAnalysis();
            analyze(true);
        } else {
            $('#pv_' + (window.multipv + 1)).remove();
        }

        updateSF18PmButtons();
    }
}

function importPv(multipv) {
    stopAnalysis();
    var tmpGame = createGamePointer();
    var line = window.engine_lines['import_pv_' + multipv].line;
    for (var i = 0; i < line.length; ++i) {
        var text_move = line[i];
        var move = tmpGame.move(text_move);
        if (move) {
            updateCurrentPosition(move, tmpGame);
        } else {
            console.warn('import_pv error');
            console.log(tmpGame.ascii());
            console.log(text_move);
            break;
        }
    }
    updateChessGround();
    updateStatus();
}

function analyzePressed() {
    if (!window.analysis) {
        $('#evaluationBar').css('visibility', 'visible');
    } else {
        $('#evaluationBar').css('visibility', 'hidden');
        // Clear extra PV containers; pv_1 lives in the static SF18 row.
        $('#pv_output').empty();
        for (var i = 2; i <= window.multipv; i++) {
            $('#pv_output').append('<div id="pv_' + i + '" class="pv-container"></div>');
        }
    }
    analyze(false);
}

function updateEngineControlsVisibility() {
    // No-op: ± and SHOW/HIDE buttons are rendered inside the dynamic PV HTML.
}

function stockfishPNACLModuleDidLoad() {
    window.StockfishModule = document.getElementById('stockfish_module');
    window.StockfishModule.postMessage('uci');
}

function handleCrash(event) {
    console.warn('Nacl Module crash handler method');
    console.warn(event);
    resetWebAnalysisSearchState();
    loadNaclStockfish();
}

function resetWebAnalysisSearchState() {
    webAnalysisSearchActive = false;
    webAnalysisStopRequested = false;
    webAnalysisStopReasserted = false;
    webAnalysisPendingRequest = null;
}

function startWebAnalysisRequest(request) {
    if (!window.stockfish || !request) {
        return;
    }
    webAnalysisSearchActive = true;
    webAnalysisStopRequested = false;
    webAnalysisStopReasserted = false;
    webAnalysisPendingRequest = null;
    window.stockfish.postMessage(request.positionCommand);
    window.stockfish.postMessage('setoption name multipv value ' + request.multipv);
    window.stockfish.postMessage('go infinite');
}

function queueWebAnalysisRequest(request, positionUpdate) {
    if (positionUpdate && webAnalysisSearchActive) {
        webAnalysisPendingRequest = request;
        if (!webAnalysisStopRequested && window.stockfish) {
            webAnalysisStopRequested = true;
            webAnalysisStopReasserted = false;
            window.stockfish.postMessage('stop');
        }
        return;
    }
    startWebAnalysisRequest(request);
}

function handleWebAnalysisControlMessage(line) {
    line = String(line || '').trim();
    if (webAnalysisStopRequested && !webAnalysisStopReasserted && line.indexOf('info ') === 0) {
        // The first stop can arrive before a newly-created worker has started
        // its queued search. Reassert it once analysis output proves it is live.
        webAnalysisStopReasserted = true;
        if (window.stockfish) {
            window.stockfish.postMessage('stop');
        }
    }
    if (line.indexOf('bestmove ') !== 0) {
        return webAnalysisPendingRequest !== null && line.indexOf('info ') === 0;
    }

    var nextRequest = webAnalysisPendingRequest;
    webAnalysisSearchActive = false;
    webAnalysisStopRequested = false;
    webAnalysisStopReasserted = false;
    webAnalysisPendingRequest = null;
    if (window.analysis && nextRequest) {
        startWebAnalysisRequest(nextRequest);
    }
    return true;
}

function handleMessage(event) {
    if (!event || !event.data) return;
    if (handleWebAnalysisControlMessage(event.data)) return;
    var output = formatEngineOutput(event.data);
    if (output && output.pv_index === 1) {
        // Update the static SF18 first-PV row with the same compact PV layout
        // used for additional Web MultiPV rows.
        setAnalysisRowVisible('sf18Row', true);
        var metaEl = document.getElementById('sf18Meta');
        var bodyEl = document.getElementById('sf18Pv1Body');
        if (metaEl) metaEl.innerHTML = output.meta || '';
        if (bodyEl) bodyEl.innerHTML = output.line || '';
    } else if (output && output.pv_index > 1) {
        $('#pv_' + output.pv_index).html(output.line);
    }
    var multiPvStatusEl = $('#engineMultiPVStatus');
    if (multiPvStatusEl.length) {
        multiPvStatusEl.html(window.multipv + (window.multipv > 1 ? ' lines' : ' line'));
    }
}

function loadNaclStockfish() {
    var listener = document.getElementById('listener');
    listener.addEventListener('load', stockfishPNACLModuleDidLoad, true);
    listener.addEventListener('message', function (event) {
        if (event && event.data) {
            handleMessage(event);
        }
    }, true);
    listener.addEventListener('crash', handleCrash, true);
}

function stopAnalysis() {
    if (!window.StockfishModule) {
        if (window.stockfish) {
            window.stockfish.terminate();
            window.stockfish = null;
        }
    } else {
        try {
            window.StockfishModule.postMessage('stop');
        }
        catch (err) {
            console.warn(err);
        }
    }
    resetWebAnalysisSearchState();

    // Clear extra PV lines (pv_2+); pv_1 is now static HTML in sf18Row
    $('#pv_output').empty();
    for (var i = 2; i <= window.multipv; i++) {
        $('#pv_output').append('<div id="pv_' + i + '" class="pv-container"></div>');
    }

    // Ocultar la barra de evaluación cuando se detiene el análisis
    if (!window.analysis) {
        $('#evaluationBar').css('visibility', 'hidden');
    }
}

function getCountPrevMoves(node) {
    if (node.previous) {
        return getCountPrevMoves(node.previous) + 1;
    } else {
        return 0;
    }
}

function getPreviousMoves(node, format) {
    format = format || 'raw';

    if (node.previous) {
        var san = '';
        if (format === 'san') {
            if (node.half_move_num % 2 === 1) {
                san += Math.floor((node.half_move_num + 1) / 2) + ". "
            }
            san += node.move.san;
        }
        else {
            san += node.move.from + node.move.to + (node.move.promotion ? node.move.promotion : '');
        }
        return getPreviousMoves(node.previous, format) + ' ' + san;
    } else {
        return '';
    }
}

function analyze(position_update) {
    if (isLocalWebClient()) {
        window.multipv = 1;
    }

    if (!position_update) {
        if (!window.analysis) {
            window.analysis = true;
            setAnalysisRowVisible('sf18Row', true);
            var sf18Btn = document.getElementById('sf18ToggleBtn');
            if (sf18Btn) sf18Btn.textContent = 'HIDE';
            updateSF18PmButtons();
        }
        else {
            window.analysis = false;
            setSF18Placeholder();
            stopAnalysis();
            $('#engineStatus').html('');
            $('#evaluationBar').css('visibility', 'hidden');
            return;
        }
    }
    var moves;
    var startpos;
    if (webExploreMode && webExploreGame) {
        moves = '';
        startpos = 'fen ' + webExploreGame.fen();
    } else if (currentPosition === undefined) {
        moves = '';
    }
    else {
        moves = getPreviousMoves(currentPosition);
    }
    if (!window.StockfishModule) {
        if (!window.stockfish) {
            window.stockfish = new Worker('/static/js/stockfish.js');
            window.stockfish.onmessage = function (event) {
                if (event && event.data) {
                    handleMessage(event);
                }
            };
        }
    }
    else if (!window.stockfish) {
        window.stockfish = StockfishModule;
    }

    if (!startpos) {
        startpos = 'startpos';
    }
    if (!webExploreMode && setupBoardFen !== START_FEN) {
        startpos = 'fen ' + setupBoardFen;
    }
    var positionCommand = 'position ' + startpos;
    if (moves && moves.trim()) {
        positionCommand += ' moves ' + moves;
    }
    queueWebAnalysisRequest(
        { positionCommand: positionCommand, multipv: window.multipv },
        position_update
    );
}

function updateDGTPosition(data) {
    if (webExploreMode && webExploreMovesActive) {
        // Takebacks arrive as reloads. Compare with the live position so a
        // same-position reload or reconnect keeps the temporary line.
        var live = fenHash.last || gameHistory;
        var boardUpdate = (window._picoSystemInfo || {}).has_board && livePgnTreeActive &&
            ['user', 'review', 'computer', 'reload'].includes(data.play);
        if (!boardUpdate || !data.pgn || !data.fen || fenWithoutEnPassant(data.fen) === fenWithoutEnPassant(live.fen)) {
            return;
        }
    }
    setLivePgnTreeActive(true);
    var preserveExplore = webExploreMode;
    if (data.play === 'reload') {
        // Takeback / switch-sides: always rebuild the move tree from the
        // fresh PGN so the diagram and move list are in sync, even when
        // the target FEN already exists in the current fenHash (i.e. a
        // real move takeback where the previous position is in the list).
        loadDgtGame(data, { historyMerged: data.history_merged, announceLastMove: false });
        if (!goToPosition(data.fen, { preserveExplore: preserveExplore })) {
            // Variant chess or edge-cases: force the board to the server FEN.
            forcePosition(data.fen);
        }
        return;
    }
    // Even identical PGN text can contain browser-only nodes that need replacing.
    if (data.pgn && (gameHistory.hasExploreMoves || gameHistory.historyPrefixPlies !== data.history_prefix_plies
            || !isSameGameAsPgn(data.pgn))) {
        loadDgtGame(data, { historyMerged: data.history_merged });
    }
    if (!goToPosition(data.fen, { preserveExplore: preserveExplore })) {
        loadDgtGame(data, { historyMerged: data.history_merged, announceLastMove: false });
        if (!goToPosition(data.fen, { preserveExplore: preserveExplore })) {
            // Variant chess (e.g. atomic explosions): chess.js computed a different
            // FEN than the server sent.  Force the board to show the server's FEN.
            forcePosition(data.fen);
        }
    }
}

function pgnTextHasMoves(pgnText) {
    if (typeof pgnText !== 'string') {
        return false;
    }
    // Headers (especially Date) and comments can look like numbered moves.
    // Inspect only movetext, and require a move rather than a result marker.
    var movetext = pgnText.replace(
        /\[(?:"(?:\\.|[^"\\])*"|[^\]"])*\]|\{[^}]*\}|;[^\r\n]*|^%[^\r\n]*/gm,
        ' '
    );
    return /(?:^|[\s.(])(?:[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=?[QRBNqrbn])?|[O0]-[O0](?:-[O0])?|--)(?=[+#?!\s)$]|$)/.test(movetext);
}

function forcePosition(fen) {
    // For variant chess (e.g. atomic) the server sends the correct FEN but
    // chess.js has no variant support and computes a standard-rules FEN.
    // Use the last known game node for move metadata and override the display.
    if (fenHash['last']) {
        currentPosition = fenHash['last'];
        // Override the chess.js-computed FEN with the server's correct FEN
        // so that subsequent Light events and goToPosition work correctly.
        var oldFen = currentPosition.fen;
        currentPosition.fen = fen;
        fenHash[fen] = currentPosition;
        if (oldFen && oldFen !== fen) {
            delete fenHash[oldFen];
        }
    } else {
        // No moves in the game (e.g. takeback to the starting position).
        // Use the root gameHistory node so updateChessGround() has a valid
        // currentPosition object with the correct FEN to display.
        currentPosition = gameHistory;
        if (currentPosition) {
            currentPosition.fen = fen;
            fenHash[fen] = currentPosition;
        }
    }
    updateChessGround();
    updateStatus();
}

function getPgnMoveText(pgn) {
    if (!pgn) {
        return '';
    }
    return pgn
        .replace(/\[.*?\][\r\n]*/g, ' ')
        .replace(/\{[\s\S]*?\}/g, ' ')
        .replace(/\$[0-9]+/g, ' ')
        .replace(/[()]/g, ' ')
        .replace(/\s+/g, ' ')
        .trim();
}

function isSameGameAsPgn(pgnText) {
    if (!pgnText || !gameHistory) {
        return false;
    }
    return getPgnMoveText(getFullGame()) === getPgnMoveText(pgnText);
}

function formatTutorMistakeImpact(item) {
    var loss = item.centipawn_loss !== undefined ? item.centipawn_loss : item.cpl;
    var lossValue = parseInt(loss, 10);
    var parts = [];
    if (!Number.isNaN(lossValue) && lossValue > 0) {
        var lossClass = 'tutor-loss-display ';
        if (lossValue < 30) {
            lossClass += 'tutor-loss-good';
        } else if (lossValue < 50) {
            lossClass += 'tutor-loss-warn';
        } else {
            lossClass += 'tutor-loss-bad';
        }
        parts.push('CPL: <span class="' + lossClass + '" title="Centipawn loss">' + lossValue + ' cp</span>');
    }

    var scoreText = null;
    var mateValue = parseInt(item.mate, 10);
    if (!Number.isNaN(mateValue) && mateValue !== 0) {
        scoreText = '#' + mateValue;
    } else {
        var scoreValue = parseInt(item.score, 10);
        if (!Number.isNaN(scoreValue)) {
            var score = scoreValue / 100.0;
            scoreText = (score > 0 ? '+' : '') + score.toFixed(2);
        }
    }
    if (scoreText !== null) {
        var scoreClass = 'score-display';
        if (String(scoreText).includes('#')) {
            scoreClass += ' score-mate';
        } else if (parseFloat(scoreText) > 0) {
            scoreClass += ' score-positive';
        } else if (parseFloat(scoreText) < 0) {
            scoreClass += ' score-negative';
        }
        parts.push('eval: <span class="' + scoreClass + '" title="Evaluation after the move">' + scoreText + '</span>');
    }
    if (parts.length > 0) {
        return parts.join(', ');
    }
    return 'CPL: ?';
}

function hasDefinitiveGameResult() {
    return isDefinitiveResult((gameHistory && gameHistory.result) || '');
}

function canReviewTutorMistakes() {
    var sysInfo = window._picoSystemInfo || {};
    if (Object.prototype.hasOwnProperty.call(sysInfo, 'game_started')) {
        return !Boolean(sysInfo.game_started);
    }
    return hasDefinitiveGameResult();
}

function updateTutorMistakeReviewButtons() {
    var enabled = canReviewTutorMistakes();
    var buttons = document.querySelectorAll('.tutor-mistake-analysis-btn');
    buttons.forEach(function (button) {
        button.hidden = !enabled;
        button.disabled = !enabled;
    });
}

window.updateTutorMistakeReviewButtons = updateTutorMistakeReviewButtons;

function showAnalysesTab() {
    var tabButton = document.getElementById('pills-home-tab');
    if (!tabButton) {
        return;
    }
    if (window.bootstrap && bootstrap.Tab) {
        bootstrap.Tab.getOrCreateInstance(tabButton).show();
    } else {
        tabButton.click();
    }
}

function reviewTutorMistake(halfmove) {
    if (!canReviewTutorMistakes()) {
        return;
    }
    if (!goToHalfmove(halfmove)) {
        return;
    }
    showAnalysesTab();
    if (!window.analysis) {
        analyzePressed();
    }
}

function updateTutorMistakes(mistakes) {
    var listEl = document.getElementById('tutorMistakeList');
    if (!listEl) {
        return;
    }
    listEl.innerHTML = '';
    if (!Array.isArray(mistakes) || mistakes.length === 0) {
        var emptyItem = document.createElement('li');
        emptyItem.className = 'list-group-item text-muted';
        emptyItem.textContent = 'No tutor mistakes yet';
        listEl.appendChild(emptyItem);
        return;
    }
    mistakes.forEach(function (item) {
        var entry = document.createElement('li');
        entry.className = 'list-group-item tutor-mistake-item';
        var nag = item.nag ? item.nag : '';
        var figUser = figurinizeMove(item.user_move) || (item.user_move || '');
        var figBest = figurinizeMove(item.best_move) || (item.best_move || '');
        var moveText = (item.move_no ? item.move_no + ' ' : '') + figUser + nag;
        if (item.reason === 'variation') {
            entry.innerHTML = moveText + ' \u2014 has sideline';
        } else {
            var evalDepth = parseInt(item.depth, 10);
            var evalDepthText = Number.isNaN(evalDepth) ? '' : ', <span class="depth-display">d' + evalDepth + '</span>';
            entry.innerHTML = moveText + ' \u2014 ' + formatTutorMistakeImpact(item) + ', best: ' + figBest + evalDepthText;
        }
        if (item.halfmove) {
            var mistakeHalfmove = parseInt(item.halfmove, 10);
            var explicitTargetHalfmove = parseInt(item.target_halfmove, 10);
            var targetHalfmove = !Number.isNaN(explicitTargetHalfmove)
                ? explicitTargetHalfmove
                : (mistakeHalfmove > 2 ? mistakeHalfmove - 1 : mistakeHalfmove);
            entry.dataset.halfmove = targetHalfmove;
            entry.addEventListener('click', function () {
                goToHalfmove(entry.dataset.halfmove);
            });
            var reviewButton = document.createElement('button');
            reviewButton.type = 'button';
            reviewButton.className = 'tutor-mistake-analysis-btn';
            reviewButton.textContent = 'A';
            reviewButton.title = 'Review this mistake with Web analysis';
            reviewButton.setAttribute('aria-label', 'Review this mistake with Web analysis');
            reviewButton.addEventListener('click', function (event) {
                event.preventDefault();
                event.stopPropagation();
                reviewTutorMistake(entry.dataset.halfmove);
            });
            entry.appendChild(document.createTextNode(' '));
            entry.appendChild(reviewButton);
        }
        listEl.appendChild(entry);
    });
    updateTutorMistakeReviewButtons();
    var container = listEl.parentElement;
    if (container) {
        container.scrollTop = container.scrollHeight;
    }
}

function findFenByHalfmove(halfmove) {
    if (!fenHash || !halfmove) {
        return null;
    }
    var target = parseInt(halfmove, 10);
    if (Number.isNaN(target) || target < 1) {
        return null;
    }
    for (var key in fenHash) {
        if (!Object.prototype.hasOwnProperty.call(fenHash, key)) {
            continue;
        }
        if (key === 'first' || key === 'last') {
            continue;
        }
        var node = fenHash[key];
        if (!node || typeof node !== 'object') {
            continue;
        }
        if (!node.is_mainline) {
            continue;
        }
        if (node.half_move_num === target) {
            return node.fen;
        }
    }
    return null;
}

function goToHalfmove(halfmove) {
    var fen = findFenByHalfmove(halfmove);
    if (!fen) {
        return false;
    }
    var autoExplore = webExploreMode || shouldAutoExplorePgnSelection();
    if (!goToPosition(fen, { preserveExplore: autoExplore, redraw: !autoExplore })) {
        return false;
    }
    if (autoExplore) {
        startWebExploreFromCurrentPosition();
    }
    removeHighlights();
    return true;
}

function getStartMoveNumFromFen(fen) {
    if (!fen) {
        return 1;
    }
    var parts = fen.split(' ');
    if (parts.length < 6) {
        return 1;
    }
    var turn = parts[1];
    var fullmove = parseInt(parts[5], 10);
    if (Number.isNaN(fullmove) || fullmove < 1) {
        return 1;
    }
    return ((fullmove - 1) * 2) + (turn === 'w' ? 1 : 2);
}

var MAX_BACKEND_PV_MOVES = 8;

function formatBackendAnalysisPv(pvMoves, baseFen) {
    if (!Array.isArray(pvMoves) || pvMoves.length === 0) {
        if (typeof pvMoves === 'string') {
            pvMoves = pvMoves.trim().split(/\s+/);
        } else {
            return null;
        }
    }

    var normalizedMoves = [];
    for (var i = 0; i < pvMoves.length; i++) {
        var rawMove = pvMoves[i];
        if (!rawMove) {
            continue;
        }
        if (typeof rawMove === 'string') {
            var cleaned = rawMove.trim();
            if (!cleaned) {
                continue;
            }
            var parts = cleaned.split(/\s+/);
            for (var j = 0; j < parts.length; j++) {
                if (parts[j]) {
                    normalizedMoves.push(parts[j]);
                }
            }
            continue;
        }
        if (rawMove.from && rawMove.to) {
            var promotion = rawMove.promotion ? String(rawMove.promotion) : '';
            normalizedMoves.push(rawMove.from + rawMove.to + promotion);
        }
    }
    if (normalizedMoves.length === 0) {
        return null;
    }

    // Detect whether moves are pre-computed SAN (sent by Python) or raw UCI.
    // UCI moves match exactly: [a-h][1-8][a-h][1-8] with optional promotion letter.
    // SAN moves (e4, Nf3, O-O, Qxd5+, e8=Q, etc.) do NOT match this pattern.
    // Python converts to SAN before sending; UCI is only a fallback when that fails.
    var uciPattern = /^[a-h][1-8][a-h][1-8][qrbn]?$/i;
    var movesAreSan = !uciPattern.test(normalizedMoves[0]);

    // Load the position FEN to determine turn (w/b) and full-move number.
    // For SAN moves we only need this metadata; the moves themselves are already formatted.
    // For UCI moves we also need to apply them through chess.js to obtain SAN history.
    var startMoveNum = 1;
    var baseTurn = 'w';
    var fenForMeta = baseFen || (currentPosition && currentPosition.fen) || '';
    if (fenForMeta) {
        var metaGame = new Chess();
        if (metaGame.load(fenForMeta, chessGameType)) {
            startMoveNum = baseFen
                ? getStartMoveNumFromFen(baseFen)
                : (getCountPrevMoves(currentPosition) + 1);
            baseTurn = metaGame.turn();
        } else if (baseFen && currentPosition && currentPosition.fen) {
            var metaGame2 = new Chess();
            if (metaGame2.load(currentPosition.fen, chessGameType)) {
                startMoveNum = getCountPrevMoves(currentPosition) + 1;
                baseTurn = metaGame2.turn();
            }
        }
    }

    var formattedMoves;
    if (movesAreSan) {
        // Python pre-computed SAN: figurinize each string directly.
        // No chess.js move application needed — avoids FEN/move-application failures.
        formattedMoves = normalizedMoves.map(function (m) { return figurinizeMove(m); });
    } else {
        // Raw UCI fallback: apply moves through chess.js to obtain SAN, then figurinize.
        function applyBackendMove(game, moveText) {
            if (!moveText || typeof moveText !== 'string') { return null; }
            var c = moveText.trim();
            if (!c) { return null; }
            var uciMatch = c.match(/^([a-h][1-8])([a-h][1-8])([qrbn])?$/i);
            if (uciMatch) {
                var from = uciMatch[1], to = uciMatch[2];
                var promo = uciMatch[3] ? uciMatch[3].toLowerCase() : '';
                return promo ? game.move({ from: from, to: to, promotion: promo })
                    : game.move({ from: from, to: to });
            }
            return game.move(c, { sloppy: true });
        }

        var uciGame = new Chess();
        var loaded = false;
        if (baseFen && uciGame.load(baseFen, chessGameType)) {
            loaded = true;
        } else if (currentPosition && currentPosition.fen
            && uciGame.load(currentPosition.fen, chessGameType)) {
            loaded = true;
        }
        if (!loaded) { return null; }

        for (var k = 0; k < normalizedMoves.length; k++) {
            if (!applyBackendMove(uciGame, normalizedMoves[k])) { break; }
        }
        var history = uciGame.history();
        if (history.length === 0) { return null; }
        formattedMoves = history.map(function (m) { return figurinizeMove(m); });
    }

    if (!formattedMoves || formattedMoves.length === 0) { return null; }

    var moveNumber = Math.floor((startMoveNum + 1) / 2);
    var firstMoveText = (baseTurn === 'w') ? moveNumber + '. ' : moveNumber + '... ';
    firstMoveText += formattedMoves[0];

    var continuationText = '';
    var currentMoveNum = startMoveNum;
    for (var n = 1; n < formattedMoves.length; n++) {
        currentMoveNum++;
        if (currentMoveNum % 2 === 1) {
            continuationText += Math.floor((currentMoveNum + 1) / 2) + '. ';
        }
        continuationText += formattedMoves[n] + ' ';
    }

    return {
        firstMove: firstMoveText,
        continuation: continuationText.trim()
    };
}

function backendAnalysisLines(analysis) {
    if (!analysis) return [];
    if (Array.isArray(analysis.lines) && analysis.lines.length > 0) {
        return analysis.lines.slice(0, 3);
    }
    return [analysis];
}

function backendAnalysisLineHtml(line, fen, index, lineCount) {
    var scoreText = '?';
    if (line.mate) {
        scoreText = '#' + line.mate;
    } else if (line.score !== null && line.score !== undefined) {
        var numericScore = line.score / 100.0;
        scoreText = (numericScore > 0 ? '+' : '') + numericScore.toFixed(2);
    }
    var scoreClass = 'score-display';
    if (String(scoreText).includes('#')) {
        scoreClass += ' score-mate';
    } else if (scoreText !== '?' && parseFloat(scoreText) > 0) {
        scoreClass += ' score-positive';
    } else if (scoreText !== '?' && parseFloat(scoreText) < 0) {
        scoreClass += ' score-negative';
    }
    var pvMoves = Array.isArray(line.pv) ? line.pv.slice(0, MAX_BACKEND_PV_MOVES) : [];
    var pvFormatted = formatBackendAnalysisPv(pvMoves, fen);
    var bodyHtml = '<div class="backend-pv-line">';
    if (lineCount > 1) {
        var rank = Number(line.multipv) || (index + 1);
        bodyHtml += '<span class="backend-pv-rank" aria-label="Analysis line ' + rank + '">' + rank + '</span>';
    }
    if (typeof line.depth === 'number') {
        bodyHtml += '<span class="depth-display">d' + line.depth + '</span>';
    }
    bodyHtml += '<span class="' + scoreClass + '">' + scoreText + '</span>';
    if (pvFormatted) {
        bodyHtml += '<span class="first-move">' + pvFormatted.firstMove + '</span>';
        if (pvFormatted.continuation) {
            bodyHtml += '<span class="continuation-moves">' + pvFormatted.continuation + '</span>';
        }
    } else if (pvMoves.length > 0) {
        bodyHtml += '<span class="pv-display">' + pvMoves.join(' ') + '</span>';
    }
    return bodyHtml + '</div>';
}

// Update the static engine-row elements with live analysis data.
function updateBackendAnalysisLine(analysis) {
    if (!analysis) {
        setEngineLinePlaceholder();
        return;
    }
    setAnalysisRowVisible('engineRow', true);
    updateBackendAnalysisSourceBadge(analysis.source);
    var lines = backendAnalysisLines(analysis);

    // Depth is rendered per PV because MultiPV lines can arrive at different depths.
    var metaEl = document.getElementById('engineMeta');
    if (metaEl) {
        metaEl.innerHTML = '';
    }
    var bodyEl = document.getElementById('enginePvBody');
    if (bodyEl) {
        var bodyHtml = '';
        for (var i = 0; i < lines.length; i++) {
            bodyHtml += backendAnalysisLineHtml(lines[i], analysis.fen, i, lines.length);
        }
        bodyEl.innerHTML = bodyHtml;
    }
    // Button text: HIDE (analysis is showing)
    var btn = document.getElementById('engineToggleBtn');
    if (btn) btn.textContent = 'HIDE';
}

var analysisDisplayVisible = false;
var lastServerAnalysis = null;
var lastServerAnalysisKey = null;
var lastServerAnalysisBySource = {
    engine: null,
    tutor: null
};

function backendAnalysisSource(analysis) {
    return String((analysis && analysis.source) || 'engine').toLowerCase() === 'tutor'
        ? 'tutor'
        : 'engine';
}

function isTutorBackendAnalysisPreferred() {
    var settings = window._picoTutorSettings || {};
    var coach = String(settings.tutor_coach || 'off').toLowerCase();
    return Boolean(settings.tutor_active || settings.tutor_watcher || coach !== 'off');
}

function analysisFenMatches(reference, candidate) {
    if (!candidate) return false;
    var referenceFen = (reference && reference.fen) || (currentPosition && currentPosition.fen) || '';
    if (!referenceFen || !candidate.fen) return true;
    return candidate.fen === referenceFen;
}

function preferredBackendAnalysis(reference) {
    var tutorAnalysis = lastServerAnalysisBySource.tutor;
    var engineAnalysis = lastServerAnalysisBySource.engine;
    if (isTutorBackendAnalysisPreferred() && analysisFenMatches(reference, tutorAnalysis)) {
        return tutorAnalysis;
    }
    if (analysisFenMatches(reference, engineAnalysis)) {
        return engineAnalysis;
    }
    if (analysisFenMatches(reference, tutorAnalysis)) {
        return tutorAnalysis;
    }
    return reference || engineAnalysis || tutorAnalysis || null;
}

function backendAnalysisKey(analysis) {
    if (!analysis) {
        return '';
    }
    return JSON.stringify({
        source: analysis.source || '',
        depth: analysis.depth,
        score: analysis.score,
        mate: analysis.mate,
        fen: analysis.fen || '',
        pv: Array.isArray(analysis.pv) ? analysis.pv : [],
        lines: Array.isArray(analysis.lines) ? analysis.lines : [],
        suppress_engine_line: !!analysis.suppress_engine_line
    });
}

// Ponder mode: real-time single-line display in #DGTClockText
// Format: "24. Dxe5+ d27 +2.34" in Dutch (all on one line, updated on every Analysis event)
var analysisClockData = null;

function isAnalysisClockMode(mode) {
    var resolvedMode = mode || (window._picoSystemInfo || {}).interaction_mode;
    return resolvedMode === 'ponder';
}

function analysisClockModeChanged(previousMode, nextMode) {
    return (previousMode === 'ponder') !== (nextMode === 'ponder');
}

function updateAnalysisClockSystemInfo(message) {
    var update = message || {};
    var systemInfo = window._picoSystemInfo = window._picoSystemInfo || {};
    var previousMode = systemInfo.interaction_mode;
    Object.assign(systemInfo, update);
    if (Object.prototype.hasOwnProperty.call(update, 'language')) {
        window._picoCurrentSettings = window._picoCurrentSettings || {};
        window._picoCurrentSettings.language = update.language;
    }
    return analysisClockModeChanged(previousMode, systemInfo.interaction_mode);
}

function analysisClockLanguage() {
    var settings = window._picoCurrentSettings || {};
    var systemInfo = window._picoSystemInfo || {};
    return String(settings.language || systemInfo.language || 'en').toLowerCase();
}

function localizeSanPieceLetters(san, language) {
    var pieceLetters = {
        de: { R: 'T', N: 'S', B: 'L', Q: 'D' },
        nl: { R: 'T', N: 'P', B: 'L', Q: 'D' },
        fr: { R: 'T', N: 'C', B: 'F', Q: 'D', K: 'R' },
        es: { R: 'T', N: 'C', B: 'A', Q: 'D', K: 'R' },
        it: { R: 'T', N: 'C', B: 'A', Q: 'D', K: 'R' }
    };
    var languageMap = pieceLetters[String(language || 'en').toLowerCase()];
    if (!languageMap || !san) return san;
    return san.replace(/[RNBQK]/g, function (piece) {
        return languageMap[piece] || piece;
    });
}

function _buildAnalysisClockLine(analysis) {
    var parts = [];
    var fen = analysis.fen || '';
    var pv = Array.isArray(analysis.pv) ? analysis.pv : [];
    if (pv.length > 0) {
        var moveNum = 1;
        var isBlack = false;
        if (fen) {
            var fp = fen.split(/\s+/);
            if (fp.length >= 6) {
                var n = parseInt(fp[5], 10);
                if (!isNaN(n) && n >= 1) moveNum = n;
            }
            isBlack = (fp[1] === 'b');
        }
        var raw = typeof pv[0] === 'string' ? pv[0].trim() : '';
        var san = null;
        if (raw) {
            if (/^[a-h][1-8][a-h][1-8][qrbn]?$/i.test(raw)) {
                // UCI fallback — convert to SAN via chess.js
                if (fen) {
                    try {
                        var b = new Chess(fen, chessGameType);
                        var mv = b.move({
                            from: raw.slice(0, 2), to: raw.slice(2, 4),
                            promotion: raw[4] || undefined
                        });
                        if (mv) san = mv.san;
                    } catch (e) { }
                }
                if (!san) san = raw;  // keep raw UCI if conversion fails
            } else {
                san = raw;  // already SAN (pre-converted by backend)
            }
        }
        if (san) {
            san = localizeSanPieceLetters(san, analysisClockLanguage());
            // "24. Pc4" for white in Dutch, "24...Pc4" for black
            parts.push(isBlack ? moveNum + '...' + san : moveNum + '. ' + san);
        }
    }
    if (typeof analysis.depth === 'number') {
        parts.push('d' + analysis.depth);
    }
    if (analysis.mate) {
        parts.push('#' + analysis.mate);
    } else if (analysis.score !== null && analysis.score !== undefined) {
        var s = analysis.score / 100.0;
        parts.push((s > 0 ? '+' : '') + s.toFixed(2));
    }
    return parts.join(' ');
}

function stopAnalysisClock(clearText) {
    analysisClockData = null;
    // Do NOT clear by default — this is also called from ws.onopen and case
    // 'Game', where clearing would wipe Normal-mode clock times.
    if (clearText && isAnalysisClockMode()) {
        dgtClockTextEl.html('');
    }
}

// In Ponder the clock shows the analysis line instead of the backend's clock text.
// A finished position gets no new analysis, so keep the backend's result text
// (e.g. "Checkmate") until the board shows another position (#527).
var lastPositionFen = '';
var finishedPositionFen = null;
var finishedPositionClockText = null;

function isTerminalPosition(fen) {
    return !!terminalPositionText(fen);
}

function terminalPositionText(fen) {
    if (!fen) return '';
    try {
        var board = new Chess(fen, chessGameType);
        if (board.in_checkmate()) return 'Checkmate';
        if (board.in_stalemate()) return 'Stalemate';
    } catch (e) {
        // Some variants cannot be interpreted by the browser chess library.
    }
    return '';
}

function markFinishedPosition() {
    if (finishedPositionFen !== lastPositionFen) {
        finishedPositionClockText = null;
    }
    finishedPositionFen = lastPositionFen;
    stopAnalysisClock(false);
}

function updateFinishedPosition(fen) {
    lastPositionFen = fen || '';
    if (finishedPositionFen !== null && lastPositionFen !== finishedPositionFen) {
        finishedPositionFen = null;
        finishedPositionClockText = null;
        if (isAnalysisClockMode()) {
            dgtClockTextEl.html('');
        }
    }
}

function showsFinishedPosition() {
    return finishedPositionFen !== null && finishedPositionFen === lastPositionFen;
}

function showBackendClockText(text, gameResult) {
    if (showsFinishedPosition() && gameResult) {
        finishedPositionClockText = text;
    }
    if (!isAnalysisClockMode()) {
        dgtClockTextEl.html(text);
    } else if (showsFinishedPosition()) {
        dgtClockTextEl.html(finishedPositionClockText === null ? text : finishedPositionClockText);
    }
}

function enterAnalysisClockMode() {
    // A declared result can leave a playable board for post-game analysis.
    if (showsFinishedPosition() && !isTerminalPosition(lastPositionFen)) {
        finishedPositionFen = null;
        finishedPositionClockText = null;
    }
    stopAnalysisClock();
    dgtClockTextEl.html(showsFinishedPosition() ? finishedPositionClockText || '' : '');
}

function updateAnalysisClock(analysis) {
    if (showsFinishedPosition()) { analysisClockData = null; return; }
    if (!analysis || analysis.clear) { stopAnalysisClock(true); return; }
    analysisClockData = analysis;
    if (!isAnalysisClockMode()) return;
    var line = _buildAnalysisClockLine(analysis);
    if (line) dgtClockTextEl.html(line);
}

function setAnalysisRowVisible(rowId, visible) {
    var row = document.getElementById(rowId);
    if (row) row.classList.toggle('analysis-row-collapsed', !visible);
    updateAnalysisRowSeparator();
}

function updateAnalysisRowSeparator() {
    var separator = document.getElementById('analysisRowSeparator');
    var engineRow = document.getElementById('engineRow');
    var sf18Row = document.getElementById('sf18Row');
    var rightPanel = document.getElementById('right-panel');
    if (!separator || !engineRow || !sf18Row) return;
    var engineVisible = !engineRow.classList.contains('analysis-row-collapsed');
    var sf18Visible = !sf18Row.classList.contains('analysis-row-collapsed');
    var visibleRows = (engineVisible ? 1 : 0) + (sf18Visible ? 1 : 0);
    var bothVisible = visibleRows === 2;
    separator.classList.toggle('analysis-row-collapsed', !bothVisible);
    if (rightPanel) {
        rightPanel.classList.toggle('analysis-rows-none', visibleRows === 0);
        rightPanel.classList.toggle('analysis-rows-one', visibleRows === 1);
        rightPanel.classList.toggle('analysis-rows-two', visibleRows === 2);
    }
}

// Clear engine analysis content; reset button to SHOW.
function setEngineLinePlaceholder() {
    var metaEl = document.getElementById('engineMeta');
    var bodyEl = document.getElementById('enginePvBody');
    var btn = document.getElementById('engineToggleBtn');
    if (metaEl) metaEl.innerHTML = '';
    if (bodyEl) bodyEl.innerHTML = '';
    if (btn) btn.textContent = 'SHOW';
    setAnalysisRowVisible('engineRow', false);
}

function updateBackendAnalysisSourceBadge(source) {
    var badge = document.getElementById('backendAnalysisSourceBadge');
    if (!badge) return;
    var normalized = String(source || 'engine').toLowerCase();
    var isTutor = normalized === 'tutor';
    badge.textContent = isTutor ? 'T' : 'E';
    badge.title = isTutor
        ? 'Pico backend analysis source: Tutor'
        : 'Pico backend analysis source: selected engine';
    badge.classList.toggle('tutor-source', isTutor);
    badge.classList.toggle('engine-source', !isTutor);
}

// Update ± button visibility and disabled state based on SF18 running state and multipv count.
function updateSF18PmButtons() {
    var group = document.getElementById('sf18PmGroup');
    var minusBtn = document.getElementById('analyzeMinus');
    var plusBtn = document.getElementById('analyzePlus');
    if (!group) return;
    if (!window.analysis || isLocalWebClient()) {
        $(group).hide();
    } else {
        $(group).show();
        if (minusBtn) minusBtn.disabled = (window.multipv <= 1);
        if (plusBtn) plusBtn.disabled = false;
    }
}

// Clear SF18 first-PV content; reset button to SHOW.
function setSF18Placeholder() {
    var metaEl = document.getElementById('sf18Meta');
    var bodyEl = document.getElementById('sf18Pv1Body');
    var btn = document.getElementById('sf18ToggleBtn');
    if (metaEl) metaEl.innerHTML = '';
    if (bodyEl) bodyEl.innerHTML = '';
    if (btn) btn.textContent = 'SHOW';
    setAnalysisRowVisible('sf18Row', false);
    // Clear extra PV lines
    $('#pv_output').empty();
    updateSF18PmButtons();
}

function updateBackendAnalysis(analysis) {
    if (!analysis) {
        lastServerAnalysis = null;
        lastServerAnalysisKey = null;
        lastServerAnalysisBySource.engine = null;
        lastServerAnalysisBySource.tutor = null;
        updateBackendAnalysisSourceBadge('engine');
        // Clear content but keep button state
        var metaEl = document.getElementById('engineMeta');
        var bodyEl = document.getElementById('enginePvBody');
        if (metaEl) metaEl.innerHTML = '';
        if (bodyEl) bodyEl.innerHTML = '';
        return;
    }
    // Upstream: explicit clear signal resets the engine line to placeholder state.
    if (analysis.clear) {
        lastServerAnalysisBySource[backendAnalysisSource(analysis)] = null;
        var remainingAnalysis = preferredBackendAnalysis(null);
        var remainingKey = backendAnalysisKey(remainingAnalysis);
        var remainingUnchanged = remainingKey === lastServerAnalysisKey;
        lastServerAnalysis = remainingAnalysis;
        lastServerAnalysisKey = remainingKey;
        if (!remainingAnalysis) {
            updateBackendAnalysisSourceBadge(analysis.source);
            setEngineLinePlaceholder();
        } else if (analysisDisplayVisible && !remainingUnchanged) {
            updateBackendAnalysisLine(remainingAnalysis);
        }
        return;
    }
    lastServerAnalysisBySource[backendAnalysisSource(analysis)] = analysis;
    var displayAnalysis = preferredBackendAnalysis(analysis);
    var analysisKey = backendAnalysisKey(displayAnalysis);
    var unchanged = analysisKey === lastServerAnalysisKey;
    lastServerAnalysis = displayAnalysis;
    lastServerAnalysisKey = analysisKey;
    if (!analysisDisplayVisible || unchanged) {
        return;
    }
    updateBackendAnalysisLine(displayAnalysis);
}

function goToDGTFen() {
    stopWebExploreMode(false);
    $.get('/dgt', { action: 'get_last_move' }, function (data) {
        if (data && data.fen) {
            if (data.play === 'newgame' && !pgnTextHasMoves(data.pgn)) {
                // Server is at a fresh game — reset board and move list together,
                // same as the 'Game' WebSocket event handler does.
                var savedHeader = gameHistory.gameHeader || '';
                newBoard(data.fen);
                gameHistory.gameHeader = savedHeader;
                writeVariationTree(pgnEl, '', gameHistory);
                removeHighlights();
                removeArrow();
            } else {
                updateDGTPosition(data);
                if (window.chessground1) { window.chessground1.redrawAll(); }
                highlightBoard(data.move, data.play);
                // This snapshot contains only committed moves. An engine arrow
                // is shown separately while its move is waiting to be played.
                if (data.play !== 'computer') addArrow(data.move, data.play);
                updateTutorMistakes(data.mistakes);
            }
        } else {
            // No active game: show starting position
            newBoard(START_FEN);
            removeHighlights();
            removeArrow();
        }
    }).fail(function (jqXHR, textStatus) {
        dgtClockStatusEl.html(textStatus);
    });
}

function setTitle(data) {
    window.ip_info = data;
    var ip = '';
    if (window.ip_info.ext_ip) {
        ip += ' IP: ' + window.ip_info.ext_ip;
    }
    var version = '';
    if (window.ip_info.version) {
        version = window.ip_info.version;
    } else if (window.system_info.version) {
        version = window.system_info.version;
    }
    document.title = 'Webserver Picochess ' + version + ip;
}

// copied from loadGame()
function setHeaders(data) {
    // Backend header updates describe its fresh root. The displayed PGN keeps
    // the original root of the composed history, including on reconnect.
    if (data && webHistoryMerged) {
        data = Object.assign({}, data);
        if (setupBoardFen !== START_FEN) {
            data.SetUp = '1';
            data.FEN = setupBoardFen;
        } else {
            delete data.SetUp;
            delete data.FEN;
        }
    }
    // Validar que data sea un objeto válido
    if (!data || typeof data !== 'object') {
        console.debug('setHeaders: data is not a valid object', data);
        return;
    }

    if ('FEN' in data && 'SetUp' in data) {
        if ('Variant' in data && 'Chess960' === data['Variant']) {
            chessGameType = 1; // values from chess960.js
        } else {
            chessGameType = 0;
        }
    }
    if (
        !isDefinitiveResult(data.Result) &&
        isDefinitiveResult(gameHistory.result) &&
        shouldAutoExploreLoadedFinishedPgn()
    ) {
        data = Object.assign({}, data, { Result: gameHistory.result });
    }
    gameHistory.gameHeader = getWebGameHeader(data);
    gameHistory.result = data.Result;
    gameHistory.originalHeader = data;
    var exporter = new WebExporter();
    exportGame(gameHistory, exporter, true, true, undefined, false);
    writeVariationTree(pgnEl, exporter.toString(), gameHistory);
}

function getAllInfo() {
    $.get('/info', { action: 'get_current_settings' }, function (data) {
        var wasLongNotation = useLongPgnNotation();
        window._picoCurrentSettings = window._picoCurrentSettings || {};
        Object.assign(window._picoCurrentSettings, data || {});
        if (useLongPgnNotation() !== wasLongNotation) {
            refreshPgnMoveWindow();
        }
    }).fail(function () { });
    $.get('/info', { action: 'get_system_info' }, function (data) {
        window.system_info = data;
        // Merge into _picoSystemInfo (used by the overlay) and refresh diagram
        // interactivity — in particular the has_board flag locks the diagram
        // when a physical board is the source of truth for piece positions.
        window._picoSystemInfo = window._picoSystemInfo || {};
        Object.assign(window._picoSystemInfo, data);
        updateEboardName(data);
        updateShowArtworkButton();
        updateDgtBatteryStatus();
        applyInitialWebExploreBoardPolicy();
        if (Object.prototype.hasOwnProperty.call(data, 'game_started') && window.setPicoGameActive) {
            window.setPicoGameActive(Boolean(data.game_started));
        }
        if (window.setTutorSettings && Object.prototype.hasOwnProperty.call(data, 'tutor_watcher')) {
            window.setTutorSettings(data);
        }
        if (window.chessground1) { updateChessGround(); }
        if (window.syncClockControls) { window.syncClockControls(); }
    }).fail(function (jqXHR, textStatus) {
        dgtClockStatusEl.html(textStatus);
    });
    $.get('/info', { action: 'get_ip_info' }, function (data) {
        setTitle(data);
    }).fail(function (jqXHR, textStatus) {
        dgtClockStatusEl.html(textStatus);
    });
    $.get('/info', { action: 'get_headers' }, function (data) {
        setHeaders(data);
    }).fail(function (jqXHR, textStatus) {
        dgtClockStatusEl.html(textStatus);
    });
    $.get('/info', { action: 'get_clock_text' }, function (data) {
        dgtClockTextEl.html(data);
        $.get('/info', { action: 'get_clock_state' }, function (state) {
            if (window.syncClockControls) {
                window.syncClockControls(Boolean(state && state.running));
            }
        }).fail(function () { });
    }).fail(function (jqXHR, textStatus) {
        console.warn(textStatus);
        dgtClockStatusEl.html(textStatus);
    });
    $.get('/info', { action: 'get_clock_menu_state' }, function (state) {
        setClockMenuActive(Boolean(state && state.active));
    }).fail(function () { });
}

var boardThemes = ['blue', 'green', 'metal', 'natural-wood', 'newspaper', 'soft', 'wood'];
var pieceSets = ['alpha', 'berlin', 'leipzig', 'merida', 'neo', 'uscf'];

function getCurrentBoardTheme() {
    var section = $('#xboardsection');
    for (var i = 0; i < boardThemes.length; i++) {
        if (section.hasClass(boardThemes[i])) {
            return i;
        }
    }
    return boardThemes.indexOf('natural-wood');
}

function changeBoardTheme() {
    var currentIndex = getCurrentBoardTheme();
    var newIndex = (currentIndex + 1) % boardThemes.length;
    var theme = boardThemes[newIndex];

    $('#xboardsection').removeClass(boardThemes.join(' '));
    $('#xboardsection').addClass(theme);

    var themeLink = $('#theme-' + theme);
    if (themeLink.length === 0) {
        $('head').append('<link id="theme-' + theme + '" rel="stylesheet" href="/static/css/chessground/theme_' + theme.replace('-', '_') + '.css" />');
    }

    // Persist to server so the choice survives page reloads
    var boardValue = theme.replace(/-/g, '_');
    $.ajax({
        url: '/settings/save',
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ entries: [{ key: 'web-board-theme', value: boardValue, enabled: true }] })
    });
}

function loadSavedTheme() {
    // Board theme is rendered server-side from picochess.ini — no client-side override needed
}

function getCurrentPieceSet() {
    var section = $('#xboardsection');
    for (var i = 0; i < pieceSets.length; i++) {
        if (section.hasClass(pieceSets[i])) {
            return i;
        }
    }
    return pieceSets.indexOf('merida');
}

function syncKingBadgeIcons() {
    var pieces = pieceSets.find(function (p) { return $('#xboardsection').hasClass(p); }) || 'merida';
    var base = '/static/css/chessground/images/pieces/' + pieces + '/';
    var wImg = document.getElementById('checkKingW');
    var bImg = document.getElementById('checkKingB');
    if (wImg) wImg.src = base + 'wK.svg';
    if (bImg) bImg.src = base + 'bK.svg';
}

function changePieceSet() {
    var currentIndex = getCurrentPieceSet();
    var newIndex = (currentIndex + 1) % pieceSets.length;
    var pieces = pieceSets[newIndex];

    $('#xboardsection').removeClass(pieceSets.join(' '));
    $('#xboardsection').addClass(pieces);
    syncKingBadgeIcons();

    // Persist to server so the choice survives page reloads
    $.ajax({
        url: '/settings/save',
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ entries: [{ key: 'pieces', value: pieces, enabled: true }] })
    });
}

$('#flipOrientationBtn').on('click', boardFlip);
$('#DgtSyncBtn').on('click', goToDGTFen);
$('#colorBtn').on('click', changeBoardTheme);
$('#piecesBtn').on('click', changePieceSet);
$('#backBtn').on('click', goBack);
$('#fwdBtn').on('click', goForward);
$('#startBtn').on('click', goToStart);
$('#endBtn').on('click', goToEnd);

$(window).on('load', function () {
    updateWebAudioMuteButtonVisibility();
    $('#downloadBtn').on('click', download);
    $('#uploadBtn').on('click', function () {
        window.location.href = 'upload';
    });
});

$('#ClockBtn0').on('click', clockButton0);
$('#clockMenuBackBtn').on('click', clockButton0);
$('#ClockBtn1').on('click', clockButton1);
$('#ClockBtn2').on('click', clockButton2);
$('#ClockBtn3').on('click', clockButton3);
$('#ClockBtn4').on('click', clockButton4);
$('#clockMenuForwardBtn').on('click', clockButton4);
$('#ClockLeverBtn').on('click', toggleLeverButton);
$('#clockSwitchSidesBtn').on('click', clockSwitchSides);
$('#clockPauseResumeBtn').on('click', clockPauseResume);
$('#clockEvalBtn').on('click', clockShowEvaluation);
$('#clockHintBtn').on('click', clockShowHint);

$("#ClockBtn0").mouseup(function () {
    btn = $(this);
    setTimeout(function () { btn.blur(); }, 100);
})
$("#ClockBtn1").mouseup(function () {
    btn = $(this);
    setTimeout(function () { btn.blur(); }, 100);
})
$("#ClockBtn2").mouseup(function () {
    btn = $(this);
    setTimeout(function () { btn.blur(); }, 100);
})
$("#ClockBtn3").mouseup(function () {
    btn = $(this);
    setTimeout(function () { btn.blur(); }, 100);
})
$("#ClockBtn4").mouseup(function () {
    btn = $(this);
    setTimeout(function () { btn.blur(); }, 100);
})
$("#ClockLeverBtn").mouseup(function () {
    btn = $(this);
    setTimeout(function () { btn.blur(); }, 100);
})
$("#clockEvalBtn, #clockSwitchSidesBtn, #clockPauseResumeBtn, #clockHintBtn").mouseup(function () {
    var btn = $(this);
    setTimeout(function () { btn.blur(); }, 100);
})

$(function () {
    loadSavedTheme();
    getAllInfo();
    loadWebBookList();
    // Render placeholders immediately on page load before any analysis arrives.
    setEngineLinePlaceholder();
    setSF18Placeholder();

    $('a[data-toggle="tab"]').on('shown.bs.tab', function (e) {
        updateStatus();
        var target = $(e.target).attr('data-bs-target') || $(e.target).attr('href');
        if (target === '#book') {
            loadWebBookList();
            bookDataTable.ajax.reload();
        } else if (target === '#games') {
            gameDataTable.ajax.reload();
        }
    });
    window.engine_lines = {};
    window.multipv = 1;

    $(document).keydown(function (e) {
        if (e.keyCode === 39) { // right arrow
            if (e.ctrlKey) {
                $('#endBtn').click();
            } else {
                $('#fwdBtn').click();
            }
            return true;
        }
    });

    $(document).keydown(function (e) {
        if (e.keyCode === 37) { // left arrow
            if (e.ctrlKey) {
                $('#startBtn').click();
            } else {
                $('#backBtn').click();
            }
        }
        return true;
    });
    updateStatus();

    window.WebSocket = window.WebSocket || window.MozWebSocket || false;
    if (!window.WebSocket) {
        alert('No WebSocket Support');
    }
    else {
        // WebSocket with automatic reconnect.
        // The server syncs board state and last analysis on every new
        // connection (server.py EventHandler.open), so reconnecting
        // restores the analysis display without any extra client logic.
        var wsReconnectDelay = 2000; // start at 2 s, doubles each attempt
        var wsReconnectTimer = null;

        function connectWebSocket() {
            var ws = new WebSocket('ws://' + location.host + '/event');
            var receivedSystemInfo = false;

            ws.onopen = function () {
                // Reset backoff on successful connection.
                wsReconnectDelay = 2000;
                // A server restart creates a fresh websocket while this page
                // keeps its old HTTP-derived clock, engine and menu state.
                // Refresh those snapshots; the board itself is restored by
                // EventHandler.open without changing browser Explore state.
                getAllInfo();
                stopAnalysisClock();
                // Ensure placeholders are visible while waiting for first messages.
                setEngineLinePlaceholder();
                if (!window.analysis) setSF18Placeholder();
            };

            // Process messages from picochess
            ws.onmessage = function (e) {
                var data = JSON.parse(e.data);
                switch (data.event) {
                    case 'ExternalMode':
                        window.externalOpponentEnabled = true;
                        if (data.active) window.location.reload();
                        break;
                    case 'Fen':
                        pickPromotion(null) // reset promotion dialog if still showing
                        clearBrainHint();
                        if (data.play === 'user' || data.play === 'review' || data.play === 'reload') {
                            lastConfirmedComputerMove = null;
                            clearComputerMoveArrow();
                        }
                        updateFinishedPosition(data.fen);
                        updateDGTPosition(data);
                        // The final board and its result belong to the same update.
                        // Apply the clock text after the PGN/board redraw so a live
                        // client does not have to reconnect to see the result.
                        if (data.game_result && data.clock_text) {
                            markFinishedPosition();
                            showBackendClockText(data.clock_text, true);
                        } else if (isAnalysisClockMode() && hasDefinitiveGameResult()) {
                            // Older servers send the final PGN without result text.
                            var terminalText = terminalPositionText(data.fen);
                            if (terminalText) {
                                markFinishedPosition();
                                showBackendClockText(terminalText, true);
                            }
                        }
                        if (hasDefinitiveGameResult() && window.setPicoGameActive) {
                            window.setPicoGameActive(false);
                        }
                        updateTutorMistakes(data.mistakes);
                        updateCheckCounters(data.variant, data.checks);
                        if (data.play === 'reload') {
                            removeHighlights();
                            // Force a full chessground redraw so the diagram
                            // always reflects the post-takeback position, even
                            // when the FEN was already present in the move list
                            // (the board render can otherwise be deferred/stale).
                            if (window.chessground1) { window.chessground1.redrawAll(); }
                        }
                        if (data.play === 'user') {
                            highlightBoard(data.move, 'user');
                            if (window.setPicoGameActive) window.setPicoGameActive(true);
                            if (window.setPicoEngineTurn) window.setPicoEngineTurn(false);
                        }
                        if (data.play === 'computer') {
                            confirmComputerMoveArrow(data.move, receivedSystemInfo);
                            if (!(webExploreMode && webExploreMovesActive)) highlightBoard(data.move, 'computer');
                            if (window.setPicoGameActive) window.setPicoGameActive(true);
                            if (window.setPicoEngineTurn) window.setPicoEngineTurn(true);
                        }
                        if (data.play === 'review') {
                            highlightBoard(data.move, 'review');
                        }
                        break;
                    case 'Game':
                        clearComputerMoveArrow();
                        lastConfirmedComputerMove = null;
                        resetWebExploreForPlayablePosition();
                        _tutorMoveActive = false;
                        clearBrainHint();
                        stopAnalysisClock();
                        finishedPositionFen = null;
                        finishedPositionClockText = null;
                        lastPositionFen = data.fen || '';
                        if (pgnTextHasMoves(data.pgn)) {
                            loadDgtGame(data, { historyMerged: data.history_merged });
                            if (!goToPosition(data.fen)) {
                                forcePosition(data.fen);
                            }
                        } else {
                            var savedGameHeader = gameHistory.gameHeader || '';
                            newBoard(data.fen);
                            gameHistory.gameHeader = savedGameHeader;
                            // Clear the move list — newBoard() resets the game tree but
                            // does not update the DOM, leaving the previous game's moves visible.
                            writeVariationTree(pgnEl, '', gameHistory);
                        }
                        updateTutorMistakes(data.mistakes);
                        updateCheckCounters(data.variant, data.checks);
                        // New board = no moves played yet
                        if (window.setPicoGameActive) window.setPicoGameActive(false);
                        if (window.setPicoEngineTurn) window.setPicoEngineTurn(false);
                        break;
                    case 'GameEnd':
                        markFinishedPosition();
                        if (data.clock_text) showBackendClockText(data.clock_text, true);
                        if (data.result === '1-0') {
                            talk('Game over. White wins.');
                        } else if (data.result === '0-1') {
                            talk('Game over. Black wins.');
                        } else if (data.result === '1/2-1/2') {
                            talk('Game over. Draw.');
                        } else {
                            talk('Game over.');
                        }
                        break;
                    case 'Analysis':
                        updateBackendAnalysis(data.analysis);
                        updateAnalysisClock(data.analysis);
                        break;
                    case 'BrainHint':
                        if (data.squares && data.squares.length > 0) {
                            showBrainHint(data.squares);
                        } else {
                            clearBrainHint();
                        }
                        break;
                    case 'Message':
                        boardStatusEl.text(data.msg);
                        break;
                    case 'Clock':
                        showBackendClockText(data.msg, data.game_result);
                        if (Object.prototype.hasOwnProperty.call(data, 'menu_active')) {
                            setClockMenuActive(Boolean(data.menu_active));
                        }
                        if (window.syncClockControls) {
                            if (Object.prototype.hasOwnProperty.call(data, 'running')) {
                                window.syncClockControls(Boolean(data.running));
                            } else {
                                window.syncClockControls();
                            }
                        }
                        break;
                    case 'WebAudio':
                        queueBackendAudio(data.audio);
                        break;
                    case 'Status':
                        var dgtEl = document.getElementById('picoFooterDgt');
                        if (dgtEl) {
                            if (data.eboard === 'connected') {
                                dgtEl.classList.add('footer-connected');
                                dgtEl.classList.remove('footer-disconnected');
                                dgtBoardConnected = true;
                            } else if (data.eboard === 'error' || data.eboard === 'disconnected') {
                                dgtEl.classList.remove('footer-connected');
                                dgtEl.classList.add('footer-disconnected');
                                dgtBoardConnected = false;
                            } else if (data.eboard === 'noeboard') {
                                dgtEl.classList.remove('footer-connected', 'footer-disconnected');
                                dgtBoardConnected = false;
                            }
                        }
                        updateDgtBatteryStatus();
                        break;
                    case 'TutorWatch':
                        if (data.settings && window.setTutorSettings) {
                            window.setTutorSettings(data.settings);
                        } else if (window.setTutorWatchState) {
                            window.setTutorWatchState(Boolean(data.active));
                        }
                        break;
                    case 'TutorSettings':
                        if (window.setTutorSettings) {
                            window.setTutorSettings(data.settings || data);
                        }
                        break;
                    case 'Light':
                        // The clock/LED notification can arrive after the board
                        // update when the move was automatically played.
                        if (data.move === lastConfirmedComputerMove) break;
                        clearTimeout(computerMoveArrowTimer);
                        computerMoveArrowTimer = null;
                        var tmp_board = new Chess(currentPosition.fen, chessGameType);
                        var tmp_move = tmp_board.move(data.move, { sloppy: true });
                        if (tmp_move !== null) {
                            computerside = tmp_move.color;
                            saymove(tmp_move, tmp_board);
                        }
                        // Always show highlight and arrow for computer moves,
                        // even when chess.js can't validate the move (atomic variant).
                        if (_tutorMoveActive) {
                            var _lightMove = data.move;
                            var _remaining = _tutorMoveMinMs - (Date.now() - _tutorMoveShownAt);
                            _tutorMoveActive = false;
                            _tutorMoveShownAt = 0;
                            if (_remaining > 0) {
                                computerMoveArrowTimer = setTimeout(function () {
                                    computerMoveArrowTimer = null;
                                    showComputerMoveArrow(_lightMove);
                                }, _remaining);
                                break;
                            }
                        }
                        _tutorMoveActive = false;
                        showComputerMoveArrow(data.move);
                        break;
                    case 'TutorMove':
                        showTutorMove(data.move, data.min_secs);
                        break;
                    case 'Clear':
                        break;
                    case 'Header':
                        setHeaders(data['headers']);
                        // Definitive result means game ended
                        var _res = data['headers'] && data['headers']['Result'];
                        if (isDefinitiveResult(_res)) {
                            // A finished PGN may end by resignation with legal moves
                            // remaining. Its final position is still analysable.
                            if (isTerminalPosition(lastPositionFen)) {
                                markFinishedPosition();
                            }
                            if (window.setPicoGameActive) {
                                window.setPicoGameActive(false);
                            }
                        }
                        break;
                    case 'Title':
                        setTitle(data['ip_info']);
                        break;
                    case 'Broadcast':
                        boardStatusEl.text(data.msg);
                        break;
                    case 'PromotionDlg':
                        // for e-boards that do not feature piece recognition
                        promotionDialog(data.move);
                        break;
                    case 'SystemInfo':
                        receivedSystemInfo = true;
                        // Live update of interaction_mode / play_mode so the
                        // diagram immediately locks/unlocks when mode changes.
                        var _analysisClockModeChanged = updateAnalysisClockSystemInfo(data.msg);
                        updateDgtBatteryStatus();
                        updateEboardName(data.msg);
                        updateShowArtworkButton();
                        applyInitialWebExploreBoardPolicy();
                        // Refresh the clock on entry and exit, preserving a finished
                        // position's result when entering Ponder/free-analysis mode.
                        if (_analysisClockModeChanged) {
                            if (isAnalysisClockMode()) {
                                enterAnalysisClockMode();
                            } else {
                                stopAnalysisClock();
                                dgtClockTextEl.html('');
                            }
                        }
                        if (Object.prototype.hasOwnProperty.call(data.msg, 'game_started') && window.setPicoGameActive) {
                            window.setPicoGameActive(Boolean(data.msg.game_started));
                        }
                        if (Object.prototype.hasOwnProperty.call(data.msg, 'web_audio_backend_remote')) {
                            if (window.setPicoPhoneSpeaker) {
                                window.setPicoPhoneSpeaker(Boolean(data.msg.web_audio_backend_remote));
                            } else {
                                applyWebAudioBackendRemote(Boolean(data.msg.web_audio_backend_remote));
                            }
                        }
                        if (window.setTutorSettings && Object.prototype.hasOwnProperty.call(data.msg, 'tutor_watcher')) {
                            window.setTutorSettings(data.msg);
                        }
                        // If the player name or ELO was updated, patch the PGN header
                        // object and re-render the move list so the change is visible
                        // immediately without waiting for the next game.
                        if ('user_name' in data.msg || 'user_elo' in data.msg) {
                            var _h = gameHistory.originalHeader;
                            if (_h) {
                                var _si = window._picoSystemInfo;
                                var _newName = _si.user_name || '';
                                var _newElo = _si.user_elo || '-';
                                // play_mode is "user_white" or "user_black" — use it
                                // directly so the correct PGN tag is always patched.
                                if (_si.play_mode === 'user_black') {
                                    if (_newName) { _h.Black = _newName; }
                                    _h.BlackElo = _newElo;
                                } else {
                                    // user_white or unknown — default to White
                                    if (_newName) { _h.White = _newName; }
                                    _h.WhiteElo = _newElo;
                                }
                                gameHistory.gameHeader = getWebGameHeader(_h);
                                var _pgnEl = document.getElementById('pgn');
                                if (_pgnEl) {
                                    var _exp = new WebExporter();
                                    exportGame(gameHistory, _exp, true, true, undefined, false);
                                    writeVariationTree(_pgnEl, _exp.toString(), gameHistory);
                                }
                            }
                        }
                        if (window.chessground1) { updateChessGround(); }
                        if (window.syncClockControls) { window.syncClockControls(); }
                        break;
                    default:
                        console.warn(data);
                }
            };

            ws.onclose = function () {
                dgtClockStatusEl.html('connecting…');
                // Stop client-side web analysis (in-browser Stockfish).
                // Server-side analysis display is preserved; the server will
                // re-send the cached analysis payload on reconnect.
                if (window.analysis || window.stockfish) {
                    window.analysis = false;
                    setSF18Placeholder();
                    stopAnalysis();
                    $('#engineStatus').html('');
                }
                // Schedule reconnect with exponential backoff (max 30 s).
                if (wsReconnectTimer) clearTimeout(wsReconnectTimer);
                wsReconnectTimer = setTimeout(function () {
                    wsReconnectTimer = null;
                    connectWebSocket();
                }, wsReconnectDelay);
                wsReconnectDelay = Math.min(wsReconnectDelay * 2, 30000);
            };

            ws.onerror = function (e) {
                // Log WS errors; onclose will fire afterward and handle reconnect.
                console.warn('WebSocket error', e);
            };
        }

        connectWebSocket();
    }

    if (navigator.mimeTypes['application/x-pnacl'] !== undefined) {
        loadNaclStockfish();
    }

    $.fn.dataTable.ext.errMode = 'throw';

    $('#bookSelect').on('click', function () {
        if (window.picoOverlay) {
            window.picoOverlay.open();
            window.picoOverlay.showWebBook();
        }
    });

    // Static bindings for persistent SHOW/HIDE and ± buttons.
    $('#engineToggleBtn').on('click', function () {
        if (analysisDisplayVisible) {
            analysisDisplayVisible = false;
            setEngineLinePlaceholder();
        } else {
            analysisDisplayVisible = true;
            if (lastServerAnalysis) {
                updateBackendAnalysisLine(lastServerAnalysis);
            } else {
                // No data yet — show HIDE so user knows it's active
                setAnalysisRowVisible('engineRow', true);
                var btn = document.getElementById('engineToggleBtn');
                if (btn) btn.textContent = 'HIDE';
            }
        }
    });
    $('#sf18ToggleBtn').on('click', analyzePressed);
    $('#webExploreToggleBtn').on('click', toggleWebExploreMode);
    applyPgnVariationVisibility();
    updateWebExploreButton();

    $('#analyzeMinus').on('click', multiPvDecrease);
    $('#analyzePlus').on('click', multiPvIncrease);
});

// promotion code taken from https://github.com/thinktt/chessg
function isPromotion(squareState, toSquare) {
    if (squareState.type !== 'p') return false
    if (toSquare.includes('8') || toSquare.includes('1')) return true
    return false
}

function html() {
    arguments[0] = { raw: arguments[0] };
    return String.raw(...arguments);
}

let setPromotion = null
async function getUserPromotion(toSquare) {
    const column = toSquare[0]
    const offSetMap = {
        'a': 0,
        'b': 12.5,
        'c': 25,
        'd': 37.5,
        'e': 50,
        'f': 62.5,
        'g': 75,
        'h': 87.5,
    }
    const leftOffset = offSetMap[column]

    let color = 'black'
    let queenTop = 87.5
    let topOffsetIncrement = -12.5

    if (toSquare.includes('8')) {
        color = 'white'
        queenTop = 0
        topOffsetIncrement = 12.5
    }

    const knightTop = queenTop + topOffsetIncrement
    const roookTop = knightTop + topOffsetIncrement
    const bishopTop = roookTop + topOffsetIncrement

    const promoChoiceHtml = html`
    <div class="promotion-overlay cg-wrap">
    <square onclick="pickPromotion('q')" style="top:${queenTop}%; left: ${leftOffset}%">
        <piece class="queen ${color}"></piece>
    </square>
    <square onclick="pickPromotion('n')" style="top:${knightTop}%; left: ${leftOffset}%">
        <piece class="knight ${color}"></piece>
    </square>
    <square onclick="pickPromotion('r')" style="top:${roookTop}%; left: ${leftOffset}%">
        <piece class="rook ${color}"></piece>
    </square>
    <square onclick="pickPromotion('b')" style="top:${bishopTop}%; left: ${leftOffset}%">
        <piece class="piece bishop ${color}"></piece>
    </square>
    </div>
    `

    const boardContainerEl = document.querySelector('.board-container')
    boardContainerEl.insertAdjacentHTML('beforeend', promoChoiceHtml)

    const piece = await new Promise(resolve => setPromotion = resolve)

    boardContainerEl.removeChild(document.querySelector('.promotion-overlay'))
    return piece
}

function pickPromotion(piece) {
    if (setPromotion) setPromotion(piece)
}

window.pickPromotion = pickPromotion
