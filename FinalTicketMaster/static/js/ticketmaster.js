$(document).ready(function () {
    $('#count').hide();
    $('#submit').on('click', validate);
    $('#finalCheck').on('click', validate_two);
    $('#join').on('click', validate_three);
    function toggleGoogleLogin() {
    const agreed = $('#agreeTerms').is(':checked') && $('#agreePrivacy').is(':checked');
        $('#googleLoginBtn').toggleClass('d-none', !agreed); //Had to be done this way, because Google's button has an !important tag attached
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
    $(document).on('submit', '.favoritedForm', function(event) {
            event.preventDefault();
            const form = $(this);
            const favBtn = form.find('#favOrNot');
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