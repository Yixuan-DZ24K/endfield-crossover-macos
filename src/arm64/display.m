// SPDX-License-Identifier: MIT
#import <AppKit/AppKit.h>
#include "geometry.h"

// Emit the ProArt's primary flag and top-down Retina rectangle for Wine.
// An ambiguous or unavailable display must leave the saved monitor alone.
int main(void)
{
    @autoreleasepool {
        NSScreen *target = nil;
        for (NSScreen *screen in NSScreen.screens) {
            CGDirectDisplayID n = [screen.deviceDescription[@"NSScreenNumber"] unsignedIntValue];
            if (CGDisplayIsBuiltin(n) || CGDisplayIsInMirrorSet(n) ||
                ![screen.localizedName localizedCaseInsensitiveContainsString:@"PA279CDV"])
                continue;
            if (target) return 2;
            target = screen;
        }
        if (!target) return 2;
        CGDirectDisplayID n = [target.deviceDescription[@"NSScreenNumber"] unsignedIntValue];
        CGRect frame = CGDisplayBounds(n), viewport;
        if (ef_safe_frame(frame, frame, target.safeAreaInsets.top, 0, &viewport) ||
            !CGRectEqualToRect(frame, viewport) || CGRectIsEmpty(frame))
            return 3;
        for (int j = 0; j <= 18; ++j) {
            for (int i = 0; i <= 32; ++i) {
                CGPoint p = CGPointMake(frame.origin.x + i * frame.size.width / 32,
                                        frame.origin.y + j * frame.size.height / 18);
                CGPoint q = ef_map_point(p, viewport, frame);
                CGPoint v = ef_map_point(q, frame, viewport);
                if (hypot(p.x-q.x, p.y-q.y) > .001 || hypot(p.x-v.x, p.y-v.y) > .001)
                    return 4;
            }
        }
        double scale = target.backingScaleFactor;
        printf("%d %.0f %.0f %.0f %.0f\n", CGDisplayIsMain(n),
               frame.origin.x * scale, frame.origin.y * scale,
               frame.size.width * scale, frame.size.height * scale);
    }
    return 0;
}
