let currentUser = '';
let userProgress = {
    completedSections: [],
    totalProgress: 0
};

$(document).ready(function() {
    $('#loginBtn').click(function() {
        currentUser = $('#username').val();
        if (currentUser) {
            $('#courseContent').show();
            loadUserProgress();
        }
    });

    $('.content-row').each(function(index) {
        $(this).append(`
            <div class="col-12 mt-3">
                <button class="btn btn-success complete-section" data-section="${index}">
                    Mark as Complete
                </button>
            </div>
        `);
    });

    $('.complete-section').click(function() {
        const section = $(this).data('section');
        if (!userProgress.completedSections.includes(section)) {
            userProgress.completedSections.push(section);
            updateProgress();
        }
    });

    // AI Feature Handlers
    $('#generateRoadmap').click(function() {
        const topic = $('#topicInput').val();
        const level = $('#levelSelect').val();
        
        $.ajax({
            url: '/api/generate-roadmap',
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify({ topic, level }),
            success: function(response) {
                $('#roadmapResult').html(`
                    <div class="alert alert-info mt-3">
                        <pre>${response.roadmap}</pre>
                    </div>
                `);
            }
        });
    });

    $('#askQuestion').click(function() {
        const question = $('#questionInput').val();
        const context = `User progress: ${JSON.stringify(userProgress)}`;
        
        $.ajax({
            url: '/api/get-help',
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify({ question, context }),
            success: function(response) {
                $('#answerResult').html(`
                    <div class="alert alert-success mt-3">
                        <pre>${response.answer}</pre>
                    </div>
                `);
            }
        });
    });

    // Initialize code editor
    const editor = ace.edit("editor");
    editor.setTheme("ace/theme/monokai");
    editor.session.setMode("ace/mode/python");

    // Socket.io connection
    const socket = io();
    let currentRoom = null;

    $('#runCode').click(function() {
        const code = editor.getValue();
        const language = $('#languageSelect').val();
        
        $.ajax({
            url: '/api/execute-code',
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify({ code, language }),
            success: function(response) {
                $('#output').text(response.output || response.error);
            }
        });
    });

    // Collaborative coding
    function joinCollabSession(roomId) {
        currentRoom = roomId;
        socket.emit('join_room', { room: roomId, username: currentUser });
    }

    editor.on('change', function() {
        if (currentRoom) {
            socket.emit('code_update', {
                room: currentRoom,
                code: editor.getValue(),
                user: currentUser
            });
        }
    });

    socket.on('code_changed', function(data) {
        if (data.user !== currentUser) {
            editor.setValue(data.code);
        }
    });

    // Load challenges
    function loadChallenges() {
        $.get('/api/challenges', function(challenges) {
            const list = challenges.map(c => `
                <div class="challenge-item">
                    <h5>${c.title}</h5>
                    <p>${c.description}</p>
                    <button class="btn btn-sm btn-primary" onclick="startChallenge(${c.id})">
                        Start Challenge (${c.points} points)
                    </button>
                </div>
            `).join('');
            $('#challengesList').html(list);
        });
    }
});

function updateProgress() {
    const totalSections = $('.content-row').length;
    userProgress.totalProgress = (userProgress.completedSections.length / totalSections) * 100;
    $('.progress-bar').css('width', userProgress.totalProgress + '%');
    
    $.ajax({
        url: '/api/track-progress',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            username: currentUser,
            progress: userProgress
        })
    });
}

function loadUserProgress() {
    // This would typically fetch progress from the server
    // For now, we'll just initialize empty progress
    userProgress = {
        completedSections: [],
        totalProgress: 0
    };
}
