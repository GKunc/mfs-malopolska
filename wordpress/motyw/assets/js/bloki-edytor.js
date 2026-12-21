/* Bloki motywu w edytorze: podgląd wyrenderowany przez PHP (inc/bloki.php). Bez kroku budowania. */
( function ( wp ) {
	var el = wp.element.createElement;
	var bloki = {
		'mfs/naglowek': [ 'MFS: nagłówek z menu', 'menu' ],
		'mfs/menu': [ 'MFS: menu w stopce', 'list-view' ],
		'mfs/naglowek-strony': [ 'MFS: nagłówek podstrony', 'heading' ],
		'mfs/nawigacja-wpisow': [ 'MFS: nawigacja między wpisami', 'leftright' ],
	};

	Object.keys( bloki ).forEach( function ( nazwa ) {
		wp.blocks.registerBlockType( nazwa, {
			apiVersion: 3,
			title: bloki[ nazwa ][ 0 ],
			icon: bloki[ nazwa ][ 1 ],
			category: 'theme',
			edit: function ( props ) {
				var edytor = wp.data.select( 'core/editor' );
				var wpis = edytor && edytor.getCurrentPostId ? edytor.getCurrentPostId() : null;
				return el(
					'div',
					wp.blockEditor.useBlockProps(),
					el( wp.serverSideRender, {
						block: nazwa,
						attributes: props.attributes,
						urlQueryArgs: typeof wpis === 'number' ? { post_id: wpis } : {},
					} )
				);
			},
			save: function () {
				return null;
			},
		} );
	} );
} )( window.wp );
