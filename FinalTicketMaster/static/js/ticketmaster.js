$(document).ready(function () {
    $('#count').hide();
    $('#submit').on('click', validate);
    $('#finalCheck').on('click', validate_two);
    $('#join').on('click', validate_three);
    function toggleGoogleLogin() {
    const agreed = $('#agreeTerms').is(':checked') && $('#agreePrivacy').is(':checked');
        $('#googleLoginBtn').toggleClass('d-none', !agreed); //Had to be done this way, because Google's button has an !important tag attached
        $('#formHome').toggleClass('d-none', !agreed);
        //and I only wanted a user to continue after agreeing.
        //https://sqkhor.com/blog/force-toggling-a-css-class
    }
    toggleGoogleLogin();
    $('#agreeTerms, #agreePrivacy').on('change', toggleGoogleLogin);
    //This took me forever because it would force refresh the page which is not what I wanted,
    //it turns out I had to intercept the data with JavaScript rather than let Django automatically handle it.
    //Was able to be thanks to: https://python.plainenglish.io/django-form-submission-without-page-refresh-using-ajax-eb5b8b565356
    function showToast(message) {
        $('#toastMessage').text(message);
        const toast = bootstrap.Toast.getOrCreateInstance(
            document.getElementById('favoriteToast')
        );
        toast.show();
    }
    function updateSelectedEventCount() {
        const checkedCount = $('.pack-event-checkbox:checked').length;
        $('#selected-event-count').text(`Selected: ${checkedCount} / 10`);
    }

    function filterPackEvents() {
        const ownerEmail = $('#pack-owner-id option:selected').data('email');
        if (!ownerEmail) {
            syncTriviaControls();
            return;
        }
        const items = $('.pack-event-item');
        for (let i = 0; i < items.length; i++) {
            const item = $(items[i]);
            const checkbox = item.find('.pack-event-checkbox');
            checkbox[0].checked = false;

            if (item.data('owner-email') === ownerEmail) {
                item.show();
            } else {
                item.hide();
            }
        }
        updateSelectedEventCount();
        syncTriviaControls();
    }

    $(document).on('change', '#pack-owner-id', filterPackEvents);
    $(document).on('change', '.pack-event-checkbox', function () {
    const checkedBoxes = $('.pack-event-checkbox:checked');
        if (checkedBoxes.length > 10) {
            this.checked = false;
            alert('You can select up to 10 events.');
        }
        updateSelectedEventCount();
    });
    if ($('#pack-owner-id').length) {
        filterPackEvents();
    }
    $(document).on('submit', '.favoritedForm', function(event) {
            event.preventDefault();
            const form = $(this);
            const favBtn = form.find('#favOrNot');
            const selectedRank = form.find('select[name="rank"]').val();
            if (selectedRank) {
                const rankNum = parseInt(selectedRank, 10);
                if (isNaN(rankNum) || rankNum < 1 || rankNum > 10) {
                    alert('Rank must be between 1 and 10.');
                    return;
                }

                const allRankSelects = $('.favoritedForm select[name="rank"]');
                const usedRanks = [];

                for (let i = 0; i < allRankSelects.length; i++) {
                    const currentSelect = allRankSelects[i];
                    if (currentSelect === form.find('select[name="rank"]')[0]) {
                        continue;
                    }
                    const otherVal = $(currentSelect).val();
                    if (otherVal) {
                        usedRanks.push(parseInt(otherVal, 10));
                    }
                }

                for (let j = 0; j < usedRanks.length; j++) {
                    if (usedRanks[j] === rankNum) {
                        alert(`Rank ${rankNum} is already assigned to another event.`);
                        return;
                    }
                }
            }
            $.ajax({
                type: 'POST',
                url: $(this).attr('action'), //Needed because I have to attach event listeners to all of the events,
                //not just the first one which caused errors in the application.
                data: $(this).serialize(),
                //https://getbootstrap.com/docs/5.3/components/toasts/
                success: function(response) {
                    if (response.result === "favorited") {
                        showToast("The event was successfully added to favorites!");
                        favBtn.html(`
                                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-heart-fill" viewBox="0 0 16 16">
                                          <path fill-rule="evenodd" d="M8 1.314C12.438-3.248 23.534 4.735 8 15-7.534 4.736 3.562-3.248 8 1.314"/>
                                        </svg> Remove From Favorites
                        `)
                    } else if (response.result === "url") {
                        favBtn.hide()
                        alert("The event could not be processed as it lacks a valid url.");
                    } else {
                        favBtn.html(` 
                                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-heart-fill" viewBox="0 0 16 16">
                                          <path fill-rule="evenodd" d="M8 1.314C12.438-3.248 23.534 4.735 8 15-7.534 4.736 3.562-3.248 8 1.314"/>
                                        </svg> Add To Favorites
                        `)
                        showToast("This event has been removed from favorites.");
                    }
                },
                error: function(response) {
                    alert(`ERROR: The server could not process this request at this time. Reason: ${response.message}`);
                }
            });
        });
    if ($('#trivia-box').length) {
        pollTriviaState();
    }
});
let genre = null
let city = null
let first_name = null
let last_name = null
let email = null
let join_id = null
let join_passphrase = null
function clearAllFields() {
    $('#invalid').empty();
    $('#invalidNames').empty();
    $('#invalidJoin').empty();
    $('#groupCreatedResult').empty();
    $('#groupJoined').empty();
    $('#results').empty();
    $('#count').empty().hide()
}
function join_group(event) {
     event.preventDefault();
     $.ajax({
            type: "POST",
            url: `/join-group/`,
            dataType: "json",
            data: {
                id: join_id,
                passphrase: join_passphrase,
                csrfmiddlewaretoken: $('input[name=csrfmiddlewaretoken]').val()
            },
            success: function (data) {
                $('#invalidJoin').empty();
                if (data.success) {
                    const msg = data.message || "Success! You are now in the group.";
                    $('#groupJoined').html(`<p>${msg}</p>`);
                } else {
                    $('#groupJoined').empty();
                    const errMsg = data.error || "Sorry, but either the group no longer exists, or the passphrase is invalid.";
                    $('#invalidJoin').html(`<p class="p-3">${errMsg}</p>`);
                }
            },
            error: function (xhr) {
                $('#invalidJoin').append(`<p class="p-3">Sorry, but either the group no longer exists, or the passphrase is invalid.</p>`);
            }
        });
}
function validate(event) {
    // Prevent page from reloading: https://www.digitalocean.com/community/tutorials/submitting-ajax-forms-with-jquery
    event.preventDefault();
    genre = $('#userGenre').val().trim();
    city = $('#userCity').val().trim();
    clearAllFields("true")
    if (!genre) {
        $("#invalid").append(`<p class="p-3">Search term cannot be empty. Please enter a search term.</p>`)
    } else if (!city) {
        $("#invalid").append(`<p class="p-3">City cannot be empty. Please enter a city.</p>`)
    } else {
        callAPI()
    }
}
function validate_two(event){
    event.preventDefault()
    clearAllFields()
    callDbGenerate()
}
function validate_three(event) {
     event.preventDefault();
     join_id = $('#groupID').val().trim()
     join_passphrase = $('#groupPass').val().trim()
     const id_regex = /^[a-zA-Z0-9]{4}-[a-zA-Z0-9]{4}$/;
     const pass_regex = /^[a-zA-Z]+(-[a-zA-Z]+){3}$/;
     clearAllFields()
     if (!join_id || !id_regex.test(join_id)) {
        $("#invalidJoin").append(`<p class="p-3">That group id is invalid. Please enter a valid group id (XXXX-XXXX).</p>`)
    } else if (!join_passphrase || !pass_regex.test(join_passphrase)) {
        $("#invalidJoin").append(`<p class="p-3">That passphrase is invalid. Please enter a valid passphrase.</p>`)
    } else {
         join_group(event)
     }
}
//Reworked since it now uses google oauth.
function callDbGenerate() {
    $.ajax({
        type: "POST",
        url: `/api/create-group/`,
        dataType: "json",
        data: {
            csrfmiddlewaretoken: $('input[name=csrfmiddlewaretoken]').val()
        },
        success: function (data) {
            if (data.special === 'exists') {
                $('#groupCreatedResult').html(
                    `<em>Please exit your current group to generate a new group. </em> <br> Current Group Information <br> GROUP ID: <b>${data.group_id}</b> <br> PASSPHRASE: <b>${data.passphrase}</b>`
                );
            } else {
                $('#groupCreatedResult').html(
                    `GROUP ID: <b>${data.group_id}</b> <br> PASSPHRASE: <b>${data.passphrase}</b>`
                );
            }
        },
        error: function (xhr) {
            $('#invalidNames').append(`<p class="p-3">Sorry, but the request failed. Status: ${xhr.responseText}</p>`)
        }
    });
}
function callAPI() {
    $('#count').hide()
    $.ajax({
        type: "GET",
        url: `/api/${city}/${genre}`,
  dataType: "html",
  success: function(data) {
            $('#invalid').empty();
            $('#results').html(data);

           },
  error: function(xhr, status, err) {
            clearAllFields("true")
            $('#count').hide();
            // https://stackoverflow.com/questions/1637019/how-to-get-the-jquery-ajax-error-response-text
            $('#results').html(`<h1 class="display-1 fw-bolder text-danger text-center">Sorry, but the request returned error code ${xhr.status}. Please try again later.</h1>`);
           }
    });
}
let fav_name = null;
let fav_url = null;
let fav_image = null;
let fav_date = null;
let fav_date_time = null;
let fav_venue_name = null;
let fav_address_line = null;
let fav_venue_city = null;
let fav_venue_state = null;

function save_favorite(event) {
    event.preventDefault();
    fav_name = $('#favName').val();
    fav_url = $('#favUrl').val();
    fav_image = $('#favImage').val();
    fav_date = $('#favDate').val();
    fav_date_time = $('#favDateTime').val();
    fav_venue_name = $('#favVenueName').val();
    fav_address_line = $('#favAddressLine').val();
    fav_venue_city = $('#favVenueCity').val();
    fav_venue_state = $('#favVenueState').val();
    $.ajax({
        type: "POST",
        url: `favorite/add/`,
        dataType: "json",
        data: {
            name: fav_name,
            url: fav_url,
            image: fav_image,
            date: fav_date,
            date_time: fav_date_time,
            venue_name: fav_venue_name,
            address_line: fav_address_line,
            venue_city: fav_venue_city,
            venue_state: fav_venue_state,
            csrfmiddlewaretoken: $('input[name=csrfmiddlewaretoken]').val()
        },
        success: function (data) {
            $('#favMessage').html(`<p class="p-3">${data.message}</p>`);
        },
        error: function (xhr) {
            $('#favMessage').html(`<p class="p-3">Sorry, that failed. Status: ${xhr.status}</p>`);
        }
    });
}
let secondsLeft = 0;

function getTriviaGroupId() {
    return $('#trivia-box').data('group-id') || null;
}

function renderTrivia(data) {
     if (data.phase === 'active') {
         $('#pack-owner-id').prop('disabled', true);
         $('#start-trivia-btn').prop('disabled', true);
     } else {
         syncTriviaControls();
     }
    const scoreboardList = $('#trivia-scoreboard');
    if (scoreboardList.length && data.members) {
        const scoreItems = [];
        for (let i = 0; i < data.members.length; i++) {
            const m = data.members[i];
            scoreItems.push(`<li>${m.first_name} — ${m.score} pts</li>`);
        }
        scoreboardList.html(scoreItems.join(''));
    }
    secondsLeft = data.seconds_left ?? 0;
    $('#trivia-timer').text(`${secondsLeft}s`);
    const currentRound = data.current_round ?? 0;
    const totalRounds = data.total_rounds ?? 0;
    $('#trivia-round').text(`Round ${currentRound}/${totalRounds}`);
    if (data.phase === 'lobby') {
        $('#trivia-box').html('<p>Waiting for host to start a trivia matchup...</p>');
    } else if (data.phase === 'finished') {
        const topThree = data.top_three || [];
        const listItems = [];
        for (let i = 0; i < topThree.length; i++) {
            const m = topThree[i];
            listItems.push(`<li>${m.first_name} — ${m.score} pts</li>`);
        }
        const top3 = listItems.join('');
        $('#trivia-box').html(`<h4>Matchup Over — Top 3</h4><ol>${top3}</ol>`);
    } else {
        const options = data.options || [];
        const buttonList = [];
        for (let i = 0; i < options.length; i++) {
            const opt = options[i];
            buttonList.push(`<button class="btn btn-primary pick-btn" data-id="${opt.id}">${opt.name}</button>`);
        }
        const btns = buttonList.join(' ');
        $('#trivia-box').html(`
            <p>Selected pack: <strong>${data.pack_owner_name}</strong></p>
            <h1>Which event do you think <strong>${data.pack_owner_name} would prefer?</strong></h1>
            <div>${btns}</div>
        `);
    }
}

function pollTriviaState() {
    const groupId = getTriviaGroupId();
    if (!groupId) {
        return;
    }
    $.ajax({
        type: "GET",
        url: `/api/trivia/${groupId}/state/`,
        dataType: "json",
        success: function (data) {
            renderTrivia(data);
        },
        error: function (xhr, status, err) {
            console.error("Failed to sync trivia state:", status, err);
        },
        complete: function () {
            setTimeout(pollTriviaState, 1200);
        }
    });
}
//Needed to prevent mid game interference or errors,
//Since a host who was upset their friend was losing could upend
//the entire session.
function syncTriviaControls() {
    const ownerSelect = $('#pack-owner-id');
    const startBtn = $('#start-trivia-btn');
    if (!ownerSelect.length || !startBtn.length) {
        return;
    }
    const ownerEmail = $('#pack-owner-id option:selected').data('email');
    let visibleRankedCount = 0;
    const items = $('.pack-event-item');
    for (let i = 0; i < items.length; i++) {
        const item = $(items[i]);
        if (item.data('owner-email') === ownerEmail) {
            visibleRankedCount += 1;
        }
    }
    const hasEnoughOptions = visibleRankedCount >= 2;
    //https://api.jquery.com/prop/, this is cleaner, as prop allows me to quickly
    //change the state of the button and dropdown.
    ownerSelect.prop('disabled', false);
    startBtn.prop('disabled', !hasEnoughOptions);
}
$(document).on('click', '#start-trivia-btn', function () {
    const groupId = getTriviaGroupId();
    const checkedBoxes = $('.pack-event-checkbox:checked');
    const eventIds = [];
    for (let i = 0; i < checkedBoxes.length && eventIds.length < 10; i++) {
        eventIds.push($(checkedBoxes[i]).val());
    }
    $.ajax({
        type: "POST",
        url: `/api/trivia/${groupId}/start/`,
        dataType: "json",
        data: {
            pack_owner_id: $('#pack-owner-id').val(),
            'event_ids[]': eventIds,
            csrfmiddlewaretoken: $('input[name=csrfmiddlewaretoken]').val()
        },
        success: function (data) {
            if (data.ok) {
                pollTriviaState();
            } else if (data.error) {
                alert(data.error);
            }
        },
        error: function (xhr) {
            const msg = xhr.responseJSON?.error || `Request failed (${xhr.status})`;
            alert(msg);
        }
    });
});

$(document).on('click', '.pick-btn', function () {
    const groupId = getTriviaGroupId();
    $.ajax({
        type: "POST",
        url: `/api/trivia/${groupId}/pick/`,
        dataType: "json",
        data: {
            event_id: $(this).data('id'),
            csrfmiddlewaretoken: $('input[name=csrfmiddlewaretoken]').val()
        },
        success: function (data) {
            if (data.ok) {
                if (data.correct) {
                    alert('Correct! +10 points.');
                } else {
                    alert('Not quite! Good guess.');
                }
                $('.pick-btn').prop('disabled', true);
                pollTriviaState();
            } else if (data.error) {
                alert(data.error);
            }
        },
        error: function (xhr) {
            const msg = xhr.responseJSON?.error || `Request failed (${xhr.status})`;
            alert(msg);
        }
    });
});
//This is not perfect, but it is the only feasible solution that could be made without requiring a hyper-expensive
//server
setInterval(() => {
    if (secondsLeft > 0) {
        secondsLeft -= 1;
        $('#trivia-timer').text(`${secondsLeft}s`);
    }
}, 1000);

//The following is to ensure that the user has accepted TOS https://www.w3schools.com/js/js_window_location.asp
$('#googleLoginBtn').on('click', function (e) {
    const agreed = $('#agreeTerms').is(':checked') && $('#agreePrivacy').is(':checked');
    if (!agreed) {
        e.preventDefault();
        alert('Please agree to both the Terms of Service and Privacy Policy.');
        return;
    }
    e.preventDefault();
    const loginUrl = $(this).attr('href');
    $.ajax({
        type: 'POST',
        url: '/api/accept-tos/',
        data: {
            csrfmiddlewaretoken: $('input[name=csrfmiddlewaretoken]').val()
        },
        success: function () {
            window.location.href = loginUrl;
        },
        error: function (xhr) {
            if (xhr.status === 200) {
                window.location.href = loginUrl;
                return;
            }
            alert('Could not save agreement.');
        }
    });
});
$('form').on('submit', function (e) {
    if ($(this).find('button[name="register_submit"], button[name="login_submit"]').length === 0) {
        return;
    }
    const agreed = $('#agreeTerms').is(':checked') &&
                   $('#agreePrivacy').is(':checked');
    if (!agreed) {
        e.preventDefault();
        alert('Please agree to both the Terms of Service and Privacy Policy.');
    }
});
//https://getbootstrap.com/docs/5.3/customize/color-modes/
//The dark mode works simply, just get the current theme, and flip it.
//https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage Needs local storage to keep the modes working correctly.
$(document).ready(function () {
  let savedTheme = localStorage.getItem('bs-theme');
  if (!savedTheme) {
    savedTheme = $('html').attr('data-bs-theme') || 'light';
  }
  $('html').attr('data-bs-theme', savedTheme);
  if ($('html').attr('data-bs-theme') === 'dark') {
    $('#themeToggleBtn').text('Light Mode');
  } else {
    $('#themeToggleBtn').text('Dark Mode');
  }
  $('#themeToggleBtn').on('click', function () {
    if ($('html').attr('data-bs-theme') === 'dark') {
      $('html').attr('data-bs-theme', 'light');
      $('#themeToggleBtn').text('Dark Mode');
      localStorage.setItem('bs-theme', 'light');
    } else {
      $('html').attr('data-bs-theme', 'dark');
      $('#themeToggleBtn').text('Light Mode');
      localStorage.setItem('bs-theme', 'dark');
    }
  });
});