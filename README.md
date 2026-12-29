[![pypi](https://img.shields.io/pypi/v/django-managerie.svg)](https://pypi.python.org/pypi/django-managerie/)

# django-managerie

:lightbulb: Expose Django management commands as forms in the admin, like so:

![Screenshot](./screenshot.png)

## Requirements

- Django 4.2+ (this project tracks Django's end-of-life policy)
- Python 3.10+

## Installation

Install the package as you would any Python package, then add `django_managerie` to your `INSTALLED_APPS`.

### Automatic patching

This is the easiest way to get up and running.
You can have Managerie patch the admin site's dashboard view to include pseudo-models with the name "Commands"
for all apps where management commands are available, and while it's at it, it'll also include URLs of its own.

Hook up Managerie to your admin site (e.g. in `urls.py`, where you have `admin.autodiscover()`), like so:

```python
from django.contrib import admin
from django_managerie import Managerie

# ...
managerie = Managerie(admin_site=admin.site)
managerie.patch()
```

### No patching

This is likely safer (in the presence of slightly less tolerant 3rd party apps that mangle the admin, for instance),
but you can't enjoy the luxury of the Commands buttons in the admin dashboard.

```python
from django.contrib import admin
from django.conf.urls import include, url
from django_managerie import Managerie

# ...
managerie = Managerie(admin_site=admin.site)
# ...
urlpatterns = [
    # ...
    # ... url(r'^admin/', include(admin.site.urls)), ...
    url(r"^admin/", include(managerie.urls)),  # Add this!
]
```

## Usage

If you allowed Managerie to patch your admin, superusers can now see `Commands` "objects" in the admin dashboard.
If you didn't patch the admin, you can access a list of all commands through `/admin/managerie/`
(or wherever your admin is mounted).

If you click through to a command, you'll see the arguments of the command laid out as a form.
Fill the form, then hit "Execute Command", and you're done! :sparkles:

### Accessing the Django request from a managerie'd command

Managerie sets `_managerie_request` on the command instance to the current Django request.
You can use it to access the request, for instance, to get the current user.

### Accessing standard input

By default, Managerie will patch `sys.stdin` to be an empty stream.
If you need to read from standard input (e.g. long input),
set the `managerie_accepts_stdin` attribute on your command class to `True`.

This will cause Managerie to add a text-area to the form, which will be passed to the command as standard input.

Note that `sys.stdin.buffer` (binary mode) is not supported.

### Arguments with multiple values

For arguments that take a list of values (e.g. `nargs="+"`), enter one value per line.
Blank lines, and whitespace around each value, are ignored.

### Downloading the output

By default, Managerie shows the standard output of the command on the page.
If the output is large, or meant to be saved as a file,
set the `managerie_download_filename` attribute on your command class, e.g. to `"export.csv"`.

If the command succeeds, the browser will then download its standard output as a file with that name.
The standard error stream is not shown in that case.
If the command fails or exits early, the page shows the error as usual, and there is no download.

The command can also set `self.managerie_download_filename` while it is running,
e.g. to include its arguments in the filename, but the class must still have a non-empty value.

The output is written to a temporary file on the server, and the download only starts when the command has finished.

## TODO

- More `argparse` action support
- Multiple-argument support (`nargs`)
