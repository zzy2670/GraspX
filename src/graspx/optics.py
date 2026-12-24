"""Select surface reconstruction from support within the target mask."""

DEPTH_THRESHOLD = 0.8
STEREO_THRESHOLD = 0.7


def route(surface: str, valid_depth: float, stereo_support: float) -> dict:
    """A re-image action requests adjusted illumination and another view."""
    if surface not in {"diffuse", "transparent", "specular"}:
        raise ValueError("Unknown surface")
    if not (0 <= valid_depth <= 1 and 0 <= stereo_support <= 1):
        raise ValueError("Support must be in [0, 1]")
    if surface == "diffuse" and valid_depth >= DEPTH_THRESHOLD:
        action = "RGB-D point cloud"
    elif stereo_support >= STEREO_THRESHOLD:
        action = "RGB + stereo-IR reconstruction"
    else:
        action = "re-image"
    return dict(surface=surface, valid_depth=valid_depth,
                stereo_support=stereo_support, action=action)


def route_counts(surface: str, mask_pixels: int, valid_pixels: int,
                 matched_pixels: int) -> dict:
    """Both sensor counts refer to the same nonempty target mask."""
    if mask_pixels <= 0 or any(type(n) is not int or not 0 <= n <= mask_pixels
                               for n in (mask_pixels, valid_pixels, matched_pixels)):
        raise ValueError("Invalid target or support counts")
    decision = route(surface, valid_pixels / mask_pixels, matched_pixels / mask_pixels)
    return {**decision, "relight": decision["action"] == "re-image"}
