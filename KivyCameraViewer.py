import cv2
import numpy as np
from datetime import datetime
from pathlib import Path

from kivy.config import Config
# prevent double input
Config.set(
    "input",
    "mouse",
    "mouse,disable_on_activity"
)

from kivy.app import App
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Keyboard, Window
from kivy.graphics import Color, Rectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition



# Creates an "output" folder next to this Python file.
script_directory = Path(__file__).resolve().parent
output_directory = script_directory / "output"

output_directory.mkdir(
    parents=True,
    exist_ok=True
)


Window.fullscreen = "auto"

camera1 = cv2.VideoCapture(
    "/dev/video0",
    cv2.CAP_V4L2
)

camera2 = cv2.VideoCapture(
    "/dev/video2",
    cv2.CAP_V4L2
)


# Most recently captured original frame from each camera.
latest_frames = {
    1: None,
    2: None
}

# VideoWriter used by each camera.
# None means that camera is not currently recording.
video_writers = {
    1: None,
    2: None
}

# Function to size a frame inside a screen area without changing its aspect ratio.
def fit_to_area(frame, width, height):
    width = max(int(width), 1)
    height = max(int(height), 1)

    frame_height, frame_width = frame.shape[:2]

    scale = min(
        width / frame_width,
        height / frame_height
    )

    new_width = max(int(frame_width * scale), 1)
    new_height = max(int(frame_height * scale), 1)

    resized = cv2.resize(
        frame,
        (new_width, new_height)
    )

    canvas = np.zeros(
        (height, width, 3),
        dtype=np.uint8
    )

    x = (width - new_width) // 2
    y = (height - new_height) // 2

    canvas[
        y:y + new_height,
        x:x + new_width
    ] = resized

    return canvas

# Function for side-by-side camera feeds.
def split_screen(frame1, frame2, width, height):
    width = max(int(width), 2)
    height = max(int(height), 1)

    left_width = width // 2
    right_width = width - left_width

    frame1 = fit_to_area(
        frame1,
        left_width,
        height
    )

    frame2 = fit_to_area(
        frame2,
        right_width,
        height
    )

    return cv2.hconcat([
        frame1,
        frame2
    ])

# Function to full-screen one camera feed.
def full_screen(camera_number, frame1, frame2, width, height):
    if camera_number == 1:
        frame = frame1

    elif camera_number == 2:
        frame = frame2

    else:
        print(f"Invalid camera number: {camera_number}")
        return None

    return fit_to_area(
        frame,
        width,
        height
    )

# Function to create a unique filename.
def create_file_name(camera_number, file_type):
    timestamp = datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S-%f"
    )

    if file_type == "image":
        extension = "jpg"

    elif file_type == "video":
        extension = "mp4"

    else:
        raise ValueError(
            "file_type must be 'image' or 'video'"
        )

    file_name = (
        f"camera{camera_number}_"
        f"{timestamp}."
        f"{extension}"
    )

    return output_directory / file_name

# Function to save an image from a specified camera.
def save_image(camera_number):
    if camera_number not in latest_frames:
        print(
            f"Invalid camera number: "
            f"{camera_number}"
        )
        return False

    frame = latest_frames[camera_number]

    if frame is None:
        print(
            f"No frame available from "
            f"camera {camera_number}"
        )
        return False

    file_name = create_file_name(
        camera_number,
        "image"
    )

    success = cv2.imwrite(
        str(file_name),
        frame
    )

    if success:
        print(
            f"Saved image: "
            f"{file_name}"
        )
        return True

    print(
        f"Failed to save image from "
        f"camera {camera_number}"
    )
    return False

# Get the FPS reported by a camera.
def get_camera_fps(camera_number):
    if camera_number == 1:
        camera = camera1

    elif camera_number == 2:
        camera = camera2

    else:
        print(
            f"Invalid camera number: "
            f"{camera_number}"
        )
        return 30.0

    fps = camera.get(
        cv2.CAP_PROP_FPS
    )

    # Some cameras/drivers report 0 or an invalid value.
    if fps <= 0 or fps > 120:
        print(
            f"Could not determine FPS for "
            f"camera {camera_number}. "
            f"Using 30 FPS."
        )
        return 30.0

    return fps

# Function to start recording a specified camera.
def start_recording(camera_number):
    if camera_number not in video_writers:
        print(
            f"Invalid camera number: "
            f"{camera_number}"
        )
        return False

    # Don't start another recording if this camera is already recording.
    if video_writers[camera_number] is not None:
        print(
            f"Camera {camera_number} "
            f"is already recording"
        )
        return False

    frame = latest_frames[camera_number]

    if frame is None:
        print(
            f"No frame available from "
            f"camera {camera_number}"
        )
        return False

    frame_height, frame_width = frame.shape[:2]

    file_name = create_file_name(
        camera_number,
        "video"
    )

    fps = get_camera_fps(
        camera_number
    )

    fourcc = cv2.VideoWriter_fourcc(
        *"mp4v"
    )

    writer = cv2.VideoWriter(
        str(file_name),
        fourcc,
        fps,
        (frame_width, frame_height)
    )

    if not writer.isOpened():
        print(
            f"Could not start recording "
            f"camera {camera_number}"
        )

        writer.release()
        return False

    video_writers[camera_number] = writer

    print(
        f"Started recording camera "
        f"{camera_number}: {file_name}"
    )

    print(
        f"Recording FPS: {fps}"
    )

    return True

# Function to stop recording a specified camera.
def stop_recording(camera_number):
    if camera_number not in video_writers:
        print(
            f"Invalid camera number: "
            f"{camera_number}"
        )
        return False

    writer = video_writers[camera_number]

    if writer is None:
        print(
            f"Camera {camera_number} "
            f"is not recording"
        )
        return False

    writer.release()
    video_writers[camera_number] = None

    print(
        f"Stopped recording camera "
        f"{camera_number}"
    )

    return True

if not camera1.isOpened():
    print(
        "Could not open "
        "/dev/video0"
    )

    camera2.release()
    raise SystemExit


if not camera2.isOpened():
    print(
        "Could not open "
        "/dev/video2"
    )

    camera1.release()
    raise SystemExit



class CameraViewer(FloatLayout):
    # Minimum distance a touch/mouse drag must travel to count as a swipe.
    SWIPE_DISTANCE = dp(60)

    # A gesture must favor one axis by this ratio before it is treated as a swipe.
    SWIPE_AXIS_RATIO = 1.2
    TAP_DISTANCE = dp(20)

    # Animation durations in seconds.
    SCREEN_TRANSITION_DURATION = 0.25
    MENU_TRANSITION_DURATION = 0.25

    # Kivy animates this property from 0 (hidden) to 1 (fully visible).
    # A normalized value keeps the animation independent of screen dimensions.
    menu_progress = NumericProperty(0.0)

    # Horizontal order of the three display modes.
    DISPLAY_MODES = [
        "camera1",
        "split",
        "camera2"
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Each camera view has its own Screen, Image and reusable texture.
        self.screen_manager = ScreenManager(
            transition=SlideTransition(
                duration=self.SCREEN_TRANSITION_DURATION
            )
        )
        self.add_widget(self.screen_manager)

        self.camera_images = {}
        self.display_textures = {}

        # Add split first so it is shown at launch without a startup animation.
        # DISPLAY_MODES still determines the left/right navigation order.
        for mode in ("split", "camera1", "camera2"):
            screen = Screen(name=mode)
            image = Image(
                size_hint=(1, 1),
                fit_mode="fill"
            )

            self.camera_images[mode] = image
            screen.add_widget(image)
            self.screen_manager.add_widget(screen)

        self.screen_manager.current = "split"

        # The menu is a child of this FloatLayout, above the ScreenManager.
        self.options_panel = None
        self.options_camera_number = None
        self.options_buttons = []
        self.recording_button = None
        self.options_closing = False

        # Recalculate the menu position whenever its animation or size changes.
        self.bind(
            menu_progress=self.position_options_menu,
            pos=self.position_options_menu,
            size=self.position_options_menu
        )

        # Kivy keyboard events replace cv2.waitKeyEx().
        Window.bind(
            on_key_down=self.handle_key_down
        )

        # Kivy needs its own event loop, so Clock calls update_frames repeatedly.
        # An interval of 0 means "once per Kivy frame". 
        self.frame_event = Clock.schedule_interval(
            self.update_frames,
            0
        )

    @property
    def mode(self):
        # ScreenManager is now the single source of truth for the current view.
        return self.screen_manager.current

    def update_frames(self, _delta_time):

        ret1, frame1 = camera1.read()
        ret2, frame2 = camera2.read()

        if not ret1:
            print(
                "Could not read "
                "/dev/video0"
            )
            App.get_running_app().stop()
            return

        if not ret2:
            print(
                "Could not read "
                "/dev/video2"
            )
            App.get_running_app().stop()
            return

        # Store the original, unscaled frames for screenshots and recordings.
        latest_frames[1] = frame1
        latest_frames[2] = frame2

        # Record each camera independently.
        if video_writers[1] is not None:
            video_writers[1].write(
                frame1
            )

        if video_writers[2] is not None:
            video_writers[2].write(
                frame2
            )

        # During a slide, render both the incoming and outgoing screens.
        # Both use the same original camera frames, so we never read or record
        # a camera twice per update.
        modes_to_render = [self.mode]
        transition = self.screen_manager.transition

        if transition.is_active and transition.screen_out is not None:
            outgoing_mode = transition.screen_out.name
            if outgoing_mode not in modes_to_render:
                modes_to_render.append(outgoing_mode)

        for mode in modes_to_render:
            self.render_view(mode, frame1, frame2)

        self.refresh_recording_button()

    def render_view(self, mode, frame1, frame2):
        # The manager's size is valid even for a Screen that is not yet visible.
        width = max(int(self.screen_manager.width), 2)
        height = max(int(self.screen_manager.height), 1)

        if mode == "split":
            display_frame = split_screen(frame1, frame2, width, height)
        elif mode == "camera1":
            display_frame = full_screen(1, frame1, frame2, width, height)
        elif mode == "camera2":
            display_frame = full_screen(2, frame1, frame2, width, height)
        else:
            return

        self.show_frame(display_frame, mode)

    # Convert an OpenCV BGR frame into a Kivy Texture and display it.
    def show_frame(self, frame, mode):

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        # OpenCV and Kivy use opposite vertical image origins.
        rgb_frame = cv2.flip(
            rgb_frame,
            0
        )

        frame_height, frame_width = rgb_frame.shape[:2]
        texture_size = (
            frame_width,
            frame_height
        )

        # A separate texture for each screen lets both views remain live during a transition. Only recreate a texture when its size changes.
        texture = self.display_textures.get(mode)

        if texture is None or tuple(texture.size) != texture_size:
            texture = Texture.create(
                size=texture_size,
                colorfmt="rgb"
            )
            self.display_textures[mode] = texture

        texture.blit_buffer(
            rgb_frame.tobytes(),
            colorfmt="rgb",
            bufferfmt="ubyte"
        )

        image = self.camera_images[mode]
        image.texture = texture

        # Keep the redraw fix: changing pixels in a reused texture alone does not necessarily request a redraw.
        image.canvas.ask_update()

    # Handle gestures over the ScreenManager and the options panel.
    # A touch that starts on the menu is always a menu gesture, never a camera navigation gesture. This also prevents a swipe over a button from accidentally taking a screenshot or changing recording state.
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)

        if getattr(touch, "is_mouse_scrolling", False):
            return True

        if self.screen_manager.transition.is_active or self.options_closing:
            return True

        panel = self.options_panel
        button = None

        if panel is not None:
            # Ignore input while the panel is sliding into place.
            if self.menu_progress < 0.999:
                return True

            for candidate in self.options_buttons:
                if candidate.collide_point(*touch.pos):
                    button = candidate
                    button.state = "down"
                    break

        touch.ud["camera_viewer_gesture"] = {
            "start": tuple(touch.pos),
            "mode": self.mode,
            "panel": panel,
            "button": button
        }

        # Grabbing the touch ensures we receive the release event, even if the finger moves outside the widget before being released.
        touch.grab(self)
        return True

    def on_touch_move(self, touch):
        if "camera_viewer_gesture" in touch.ud:
            return True

        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        gesture = touch.ud.get("camera_viewer_gesture")

        if gesture is None:
            return super().on_touch_up(touch)

        # Kivy can deliver a normal event and a grabbed event. Process only the grabbed release so one physical gesture cannot switch twice.
        if touch.grab_current is not self:
            return True

        touch.ungrab(self)
        touch.ud.pop("camera_viewer_gesture", None)

        start_x, start_y = gesture["start"]
        end_x, end_y = touch.pos
        delta_x = end_x - start_x
        delta_y = end_y - start_y
        horizontal_distance = abs(delta_x)
        vertical_distance = abs(delta_y)

        is_horizontal = (
            horizontal_distance >= self.SWIPE_DISTANCE
            and horizontal_distance >= vertical_distance * self.SWIPE_AXIS_RATIO
        )
        is_upward = (
            delta_y >= self.SWIPE_DISTANCE
            and vertical_distance >= horizontal_distance * self.SWIPE_AXIS_RATIO
        )
        is_downward = (
            delta_y <= -self.SWIPE_DISTANCE
            and vertical_distance >= horizontal_distance * self.SWIPE_AXIS_RATIO
        )
        is_tap = (
            horizontal_distance < self.TAP_DISTANCE
            and vertical_distance < self.TAP_DISTANCE
        )

        panel = gesture["panel"]
        button = gesture["button"]

        if button is not None:
            button.state = "normal"

        if panel is not None:
            # Ignore an old touch if its menu has already closed/reopened.
            if self.options_panel is not panel or self.options_closing:
                return True

            if is_downward:
                self.close_camera_options()
            elif is_tap:
                if button is not None and button.collide_point(*touch.pos):
                    # Only a genuine tap triggers the bound button action.
                    button.trigger_action(duration=0)
                elif not panel.collide_point(start_x, start_y):
                    # Like the old Popup's auto_dismiss, tapping outside closes it.
                    self.close_camera_options()

            return True

        if (
            self.options_panel is not None
            or self.screen_manager.transition.is_active
            or gesture["mode"] != self.mode
        ):
            return True

        if is_horizontal:
            self.handle_horizontal_swipe(delta_x)
        elif is_upward:
            camera_number = self.camera_at_position(start_x)
            if camera_number is not None:
                self.show_camera_options(camera_number)

        return True

    # handle left and right swipes for camera1 <-> split <-> camera2
    def handle_horizontal_swipe(self, delta_x):

        try:
            current_index = self.DISPLAY_MODES.index(
                self.mode
            )

        except ValueError:
            # OLD: self.mode = "split"
            self.switch_view("split")
            return

        if delta_x < 0:
            # Swipe left: move toward camera 2.
            new_index = min(
                current_index + 1,
                len(self.DISPLAY_MODES) - 1
            )

        else:
            # Swipe right: move toward camera 1.
            new_index = max(
                current_index - 1,
                0
            )

        self.switch_view(self.DISPLAY_MODES[new_index])

    def switch_view(self, new_mode):
        # All navigation (swipes and keyboard) uses the same transition.
        if new_mode not in self.DISPLAY_MODES or new_mode == self.mode:
            return

        transition = self.screen_manager.transition

        # Avoid overlapping animations and accidental double swipes.
        if transition.is_active:
            return

        # Prepare the new screen before its first animated frame, avoiding a blank or stale image at the start of the transition.
        if latest_frames[1] is not None and latest_frames[2] is not None:
            self.render_view(new_mode, latest_frames[1], latest_frames[2])

        current_index = self.DISPLAY_MODES.index(self.mode)
        new_index = self.DISPLAY_MODES.index(new_mode)
        transition.direction = (
            "left" if new_index > current_index else "right"
        )

        if self.options_panel is not None:
            self.close_camera_options()

        self.screen_manager.current = new_mode

    # Return which camera camera mode for upward swipe
    def camera_at_position(self, x_position):

        if self.mode == "camera1":
            return 1

        if self.mode == "camera2":
            return 2

        if self.mode == "split":
            middle_x = self.x + (self.width / 2)

            if x_position < middle_x:
                return 1

            return 2

        return None


    def show_camera_options(self, camera_number):
        if (
            camera_number not in video_writers
            or self.options_panel is not None
            or self.screen_manager.transition.is_active
        ):
            return

        # A BoxLayout overlay slides up from below the screen.
        panel = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            padding=dp(12),
            spacing=dp(8)
        )

        with panel.canvas.before:
            Color(0.09, 0.10, 0.12, 0.97)
            background = Rectangle(pos=panel.pos, size=panel.size)

        def update_background(widget, _value):
            background.pos = widget.pos
            background.size = widget.size

        panel.bind(pos=update_background, size=update_background)

        camera_label = Label(
            text=f"Camera {camera_number} Options",
            size_hint_y=0.65
        )
        screenshot_button = Button(text="Save Screenshot")
        recording_button = Button()
        close_button = Button(text="Close")

        panel.add_widget(camera_label)
        panel.add_widget(screenshot_button)
        panel.add_widget(recording_button)
        panel.add_widget(close_button)

        screenshot_button.bind(
            on_release=lambda _button: self.handle_screenshot_option(
                camera_number
            )
        )
        recording_button.bind(
            on_release=lambda _button: self.handle_recording_option(
                camera_number
            )
        )
        close_button.bind(
            on_release=lambda _button: self.close_camera_options()
        )

        self.options_panel = panel
        self.options_camera_number = camera_number
        self.options_buttons = [
            screenshot_button,
            recording_button,
            close_button
        ]
        self.recording_button = recording_button
        self.options_closing = False

        self.refresh_recording_button()

        # Position the panel just below the display before adding it.
        self.menu_progress = 0.0
        self.position_options_menu()
        self.add_widget(panel)

        # Animate the normalized progress, which updates the panel's y value.
        Animation(
            menu_progress=1.0,
            duration=self.MENU_TRANSITION_DURATION,
            t="out_cubic"
        ).start(self)

    def position_options_menu(self, *_args):
        if self.options_panel is None:
            return

        panel = self.options_panel

        # Fit the menu on a small display while keeping the video visible.
        panel.width = self.width
        panel.height = min(dp(300), self.height * 0.78)
        panel.x = self.x

        # At progress 0, the panel's top is at the bottom of the window.
        # At progress 1, the panel's bottom is at the bottom of the window.
        panel.y = self.y - panel.height * (1.0 - self.menu_progress)

    def refresh_recording_button(self):
        if self.recording_button is None:
            return

        if video_writers[self.options_camera_number] is None:
            text = "Start Recording"
        else:
            text = "Stop Recording"

        # Also reflects recording changes made using keyboard shortcuts.
        if self.recording_button.text != text:
            self.recording_button.text = text

    def close_camera_options(self):
        if self.options_panel is None or self.options_closing:
            return

        self.options_closing = True

        # Cancel the opening animation if necessary, then reverse it.
        Animation.cancel_all(self, "menu_progress")
        animation = Animation(
            menu_progress=0.0,
            duration=self.MENU_TRANSITION_DURATION,
            t="in_cubic"
        )
        animation.bind(on_complete=self.remove_options_menu)
        animation.start(self)

    def remove_options_menu(self, *_args):
        # Remove the widget only after it has completely slid off-screen.
        if self.options_panel is not None:
            self.remove_widget(self.options_panel)

        self.options_panel = None
        self.options_camera_number = None
        self.options_buttons = []
        self.recording_button = None
        self.options_closing = False

    def handle_screenshot_option(self, camera_number):
        save_image(camera_number)
        self.close_camera_options()

    def handle_recording_option(self, camera_number):
        if video_writers[camera_number] is None:
            start_recording(camera_number)
        else:
            stop_recording(camera_number)

        self.close_camera_options()

    def handle_key_down(
        self,
        _window,
        key,
        _scancode,
        _codepoint,
        _modifiers
    ):

        if key == Keyboard.keycodes["q"]:
            App.get_running_app().stop()
            return True

        if key == Keyboard.keycodes["s"]:
            # OLD: self.mode = "split"
            self.switch_view("split")
            return True

        if key == Keyboard.keycodes["a"]:
            # OLD: self.mode = "camera1"
            self.switch_view("camera1")
            return True

        if key == Keyboard.keycodes["d"]:
            # OLD: self.mode = "camera2"
            self.switch_view("camera2")
            return True

        if key == Keyboard.keycodes["z"]:
            save_image(1)
            return True

        if key == Keyboard.keycodes["c"]:
            save_image(2)
            return True

        if key == Keyboard.keycodes["f1"]:
            start_recording(1)
            return True

        if key == Keyboard.keycodes["f2"]:
            start_recording(2)
            return True

        if key == Keyboard.keycodes["1"]:
            stop_recording(1)
            return True

        if key == Keyboard.keycodes["2"]:
            stop_recording(2)
            return True

        return False
    
    # Stop scheduled frame updates and remove Kivy input bindings.
    def stop_updates(self):

        if self.frame_event is not None:
            self.frame_event.cancel()
            self.frame_event = None

        Window.unbind(
            on_key_down=self.handle_key_down
        )

        # Stop the panel animation and clear its widgets during shutdown.
        Animation.cancel_all(self, "menu_progress")
        self.remove_options_menu()

class RaspberryPiCameraViewerApp(App):
    def build(self):
        return CameraViewer()

    # Finalize recordings and release both cameras when the app closes.
    def on_stop(self):

        if self.root is not None:
            self.root.stop_updates()

        if video_writers[1] is not None:
            stop_recording(1)

        if video_writers[2] is not None:
            stop_recording(2)

        camera1.release()
        camera2.release()


if __name__ == "__main__":
    RaspberryPiCameraViewerApp().run()
