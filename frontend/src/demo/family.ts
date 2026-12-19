// The demo's family (issue #51): plainly made-up names, so nobody takes the demo
// for a real family. Their Members exist on the demo's server, with the
// Libraries described here.

export type Doe = 'john' | 'jane' | 'tiny'

export interface FamilyMember {
  who: Doe
  name: string
  username: string
  /** One of the Member colours (assets/main.css). */
  color: 'cobalt' | 'teal' | 'plum'
  story: string
}

export const FAMILY: FamilyMember[] = [
  {
    who: 'john',
    name: 'John Doe',
    username: 'john.doe',
    color: 'cobalt',
    story:
      'Moved twenty years of music in, with every rating and play count. Jazz on weekdays, Chopin on Sundays.',
  },
  {
    who: 'jane',
    name: 'Jane Doe',
    username: 'jane.doe',
    color: 'teal',
    story: 'Electronic and indie, a playlist for every mood, and the music on her phone too.',
  },
  {
    who: 'tiny',
    name: 'Tiny Doe',
    username: 'tiny.doe',
    color: 'plum',
    story: 'Chiptune and ukulele, the same songs again and again.',
  },
]
